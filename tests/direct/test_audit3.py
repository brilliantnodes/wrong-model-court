"""Third independent audit: its M1 attack (a filer-made "outage"), now failing as it should, the new rules that fix it,
and the auditor's four kill tests for mutants that used to survive (M3)."""
import json

from .common import *  # noqa: F401,F403

JUNK_TX = "0x" + "cd" * 32
ATTACKER = "0x" + "11" * 20  # the attacker's own contract: the huge transaction was sent to it, not to AntSeed


def big_receipt(tx: str) -> bytes:
    """The auditor's receipt: a real-looking Base transaction that emitted about 12,500 empty logs, more than 4 MB of
    JSON as an RPC returns it (well under a dollar of Base gas)."""
    log = {"address": ATTACKER, "topics": [], "data": "0x", "blockNumber": "0x1", "transactionHash": tx,
           "transactionIndex": "0x1", "blockHash": "0x" + "22" * 32, "logIndex": "0x0", "removed": False}
    raw = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"transactionHash": tx, "status": "0x1", "blockNumber": "0x1",
                                                          "logs": [log] * 12500}}).encode()
    assert len(raw) > 4 * 1024 * 1024
    return raw


def junk_tx(to=ATTACKER) -> bytes:
    return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"hash": JUNK_TX, "from": "0x" + "33" * 20, "to": to,
                                                            "blockNumber": "0x1", "input": "0x"}}).encode()


def verify_junk(env, case_id, to=ATTACKER, receipt=None):
    """The attack's world: every RPC knows the huge transaction (sent to `to`) and its oversized receipt."""
    r = receipt or big_receipt(JUNK_TX)
    serve(env, GPT, rpcs=[(200, r)] * len(RPCS), txs=[(200, junk_tx(to))] * len(RPCS))
    return call(env, "verify", case_id)


def receipt_fetched(env) -> bool:
    """Whether any eth_getTransactionReceipt mock was used since the last serve()."""
    return any("eth_getTransactionReceipt" in env.vm._web_mocks[i][0].pattern for i in env.vm._web_mocks_hit)


# ------------------------------------------------------------------ M1: the auditor's attack, now dismissed


def test_m1_oversized_transaction_is_dismissed_without_reading_its_receipt(env):
    """The auditor's X1: the buyer files one minute before release time citing a real but huge Base transaction that
    is not an AntSeed audit. The court asks the RPCs for the transaction itself first; it was sent to another
    contract, so the case is dismissed at once (the deposit goes to the seller) and the receipt is never fetched."""
    open_deal(env, GPT, release=60)
    at(env, 59)
    call(env, "file_case", 0, GPT_CID, JUNK_TX, "", who="buyer", value=BOND)
    r = verify_junk(env, 0)
    assert r["decision"] == "NOT_ELIGIBLE" and r["code"] == "NE_NOT_AUDIT_TX" and "not an AntSeed audit" in r["detail"]
    assert not receipt_fetched(env)
    assert env.c.get_case(0)["state"] == "DISMISSED"
    assert env.c.credit_of(env.hex["seller"]) == str(BOND) and env.c.credit_of(env.hex["buyer"]) == "0"


def test_m1_the_auditors_717_minute_stall_is_gone(env):
    """The auditor's X1b: three such filings, each in the last minute, used to hold the seller's payment for 717
    minutes at no cost. Now the first is dismissed at its first check, the buyer's window has passed (a buyer's own
    dismissed case gives it no extra time), and the seller is paid: a delay of one minute, and the buyer lost its
    deposit."""
    open_deal(env, GPT, release=60)
    rel0 = env.c.get_deal(0)["release_at"]
    at(env, 59)
    call(env, "file_case", 0, GPT_CID, JUNK_TX, "", who="buyer", value=BOND)
    at(env, 1)
    assert verify_junk(env, 0)["code"] == "NE_NOT_AUDIT_TX"
    assert env.c.get_deal(0)["release_at"] == rel0
    env.vm.sender, env.vm.value = env.acc["buyer"], BOND
    with env.vm.expect_revert("the buyer's time to file has passed"):
        env.c.file_case(0, GPT_CID, JUNK_TX, "")
    env.vm.value = 0
    assert call(env, "release", 0)["state"] == "RELEASED"
    assert env.c.credit_of(env.hex["seller"]) == str(PRICE + BOND) and env.c.credit_of(env.hex["buyer"]) == "0"


def test_m1_the_auditors_seller_variant_is_dismissed_and_gives_the_buyer_its_hour(env):
    """The auditor's X2: the seller files the huge transaction. Dismissed at once (deposit to the buyer); the next hour
    is the buyer's, and the seller cannot refile into it."""
    open_deal(env, GPT, release=60)
    at(env, 59)
    call(env, "file_case", 0, GPT_CID, JUNK_TX, "", who="seller", value=BOND)
    assert verify_junk(env, 0)["code"] == "NE_NOT_AUDIT_TX"
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("this hour is the buyer's"):
        env.c.file_case(0, GPT_CID, JUNK_TX, "")
    env.vm.value = 0
    at(env, 30)
    file_case(env, case=GPT)
    assert verify(env, 1, case=GPT)["outcome"] == "UPHELD"
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE + 2 * BOND) and env.c.credit_of(env.hex["seller"]) == "0"


def test_m1_a_contract_creation_is_not_an_audit(env):
    open_deal(env, GPT)
    call(env, "file_case", 0, GPT_CID, JUNK_TX, "", who="buyer", value=BOND)
    serve(env, GPT, rpcs=[None] * len(RPCS), txs=[(200, junk_tx(None))] * len(RPCS))
    assert call(env, "verify", 0)["code"] == "NE_NOT_AUDIT_TX"


def test_m1_a_real_audit_with_one_rpc_lying_about_the_destination_still_verifies(env):
    """Two RPCs must agree on where the transaction was sent: one lying RPC cannot dismiss a real audit."""
    open_deal(env, GPT)
    file_case(env, case=GPT)
    txs = [tx_answer((200, GPT.receipt)) for _ in RPCS]
    txs[0] = tx_answer((200, GPT.receipt), to=ATTACKER)
    assert verify(env, 0, case=GPT, txs=txs)["outcome"] == "UPHELD"


def test_m1_one_rpc_alone_cannot_dismiss_by_destination(env):
    """Only one RPC answers about the transaction: no agreement, so no ruling (F_RECEIPT), never a dismissal."""
    open_deal(env, GPT)
    call(env, "file_case", 0, GPT_CID, JUNK_TX, "", who="buyer", value=BOND)
    serve(env, GPT, rpcs=[None] * len(RPCS), txs=[(200, junk_tx())] + [(503, b"busy")] * (len(RPCS) - 1))
    assert call(env, "verify", 0)["code"] == "F_RECEIPT"


def test_m1_audit_of_another_epoch_with_its_files_offline_is_not_an_outage(env):
    """The auditor's dead-CID variant: a real AntSeed audit whose files no gateway serves. Its epoch is read from Base
    and compared with the deal's before any file is fetched: another epoch is NE_EPOCH (dismissed, deposit lost), not
    an outage."""
    open_deal(env, epoch=35)
    file_case(env)
    r = verify(env, files={})
    assert r["code"] == "NE_EPOCH" and "epoch 34" in r["detail"] and "epoch 35" in r["detail"]


def test_m1_the_right_audit_with_its_files_offline_is_an_outage(env):
    """The same audit for the deal's own epoch and model, with no file served: that is a real outage (F_PUBLICATION),
    handled by the one adjournment per side below."""
    open_deal(env)
    file_case(env)
    assert verify(env, files={})["code"] == "F_PUBLICATION"


# ------------------------------------------------------------------ real outages: one adjournment per side, then it costs


def test_outage_stall_by_the_buyer_is_bounded_and_the_second_one_costs_the_deposit(env):
    """The auditor's 717-minute stall, replayed with a genuine outage the buyer cannot be blamed for (every RPC
    answers 503 for hours): the first case is adjourned (deposit back, the next hour is the buyer's), the second is
    dismissed (deposit to the seller), and the buyer cannot file a third because its time has passed. The payment is
    held 418 minutes, of which 239 were free; before the fix it was 717, all free."""
    open_deal(env, GPT, release=60)
    rel0 = env.c.get_deal(0)["release_at"]
    at(env, 59)
    outcomes = []
    for i in range(2):
        call(env, "file_case", 0, GPT_CID, GPT.tx, "", who="buyer", value=BOND)
        for _ in range(4):
            assert verify(env, i, case=GPT, receipt_status=503)["code"] == "F_RECEIPT"
        at(env, 60 + 4 * 30)
        outcomes.append(call(env, "expire", i)["outcome"])
        if i == 0:
            assert env.c.get_deal(0)["release_at"] - rel0 == 239
            at(env, 59)
    assert outcomes == ["ADJOURNED", "DISMISSED"]
    assert "already used its one adjournment" in env.c.get_case(1)["ruling"]["fallback"]
    d = env.c.get_deal(0)
    assert d["release_at"] - rel0 == 418 and d["adjourned"] == {"BUYER": 1, "SELLER": 0}
    env.vm.sender, env.vm.value = env.acc["buyer"], BOND
    with env.vm.expect_revert("the buyer's time to file has passed"):
        env.c.file_case(0, GPT_CID, GPT.tx, "")
    env.vm.value = 0
    assert call(env, "release", 0)["state"] == "RELEASED"
    assert env.c.credit_of(env.hex["buyer"]) == str(BOND) and env.c.credit_of(env.hex["seller"]) == str(PRICE + BOND)


def test_each_side_has_its_own_adjournment(env):
    """The seller's adjournment does not use up the buyer's: after the seller's case is adjourned, the buyer's own
    outage-only case is still adjourned (deposit back)."""
    open_deal(env, GPT, release=60 * 24)
    call(env, "file_case", 0, GPT_CID, GPT.tx, "", who="seller", value=BOND)
    verify(env, 0, case=GPT, receipt_status=503)
    at(env, 90)
    assert call(env, "expire", 0)["outcome"] == "ADJOURNED"
    file_case(env, case=GPT)
    verify(env, 1, case=GPT, receipt_status=503)
    at(env, 90)
    assert call(env, "expire", 1)["outcome"] == "ADJOURNED"
    assert env.c.get_deal(0)["adjourned"] == {"BUYER": 1, "SELLER": 1}
    assert env.c.credit_of(env.hex["buyer"]) == str(BOND) and env.c.credit_of(env.hex["seller"]) == str(BOND)


def test_seller_cannot_refile_into_the_buyers_hour_after_an_adjournment(env):
    """The auditor's X2 timing game: after its own case is adjourned, the seller used to refile at once, so the
    buyer's extra hour passed while the deal was disputed. Now the next hour is the buyer's alone."""
    open_deal(env, GPT, release=60)
    at(env, 59)
    call(env, "file_case", 0, GPT_CID, GPT.tx, "", who="seller", value=BOND)
    verify(env, 0, case=GPT, receipt_status=503)
    at(env, 90)
    assert call(env, "expire", 0)["outcome"] == "ADJOURNED"
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("this hour is the buyer's"):
        env.c.file_case(0, GPT_CID, GPT.tx, "")
    env.vm.value = 0
    at(env, 59)
    file_case(env, case=GPT)
    assert verify(env, 1, case=GPT)["outcome"] == "UPHELD"


def test_seller_may_file_again_once_the_buyers_hour_is_over(env):
    open_deal(env, GPT, release=60 * 24)
    call(env, "file_case", 0, GPT_CID, BOGUS_TX, "", who="seller", value=BOND)
    assert verify(env, 0, case=GPT, receipt=NULL_RECEIPT)["code"] == "NE_RECEIPT"
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("this hour is the buyer's"):
        env.c.file_case(0, GPT_CID, BOGUS_TX, "")
    env.vm.value = 0
    at(env, 60)
    assert call(env, "file_case", 0, GPT_CID, BOGUS_TX, "", who="seller", value=BOND)["case"] == 1


def test_model_outage_for_the_whole_hearing_window_ends_in_the_split(env):
    """The auditor's X6, now stated in the README: once the records are checked, no ruling within the hearing
    window, for any reason (here every model answer is unusable), ends in the split."""
    open_deal(env)
    file_case(env)
    assert verify(env)["decision"] == "VERIFIED"
    serve(env, DS, "not json")
    assert call(env, "hear", 0)["code"] == "M_SCHEMA"
    at(env, 60)
    assert call(env, "expire", 0)["outcome"] == "INCONCLUSIVE"


def test_one_recorded_outage_hearing_no_longer_adjourns_a_verified_case(env):
    """The auditor's X3: hearings where validators disagree leave no record, so one recorded fetch failure used to
    turn a disagreeing jury into an adjournment. Verified cases are never adjourned now: the split."""
    open_deal(env)
    file_case(env)
    assert verify(env)["decision"] == "VERIFIED"
    serve(env, DS, rulings(24), receipt_status=503)
    assert call(env, "hear", 0)["code"] == "F_RECEIPT"
    at(env, 60 + 30)
    assert call(env, "expire", 0)["outcome"] == "INCONCLUSIVE"


# ------------------------------------------------------------------ the auditor's four kill tests (M3), adapted


def test_kill_adjourned_cases_still_count_toward_the_cap(env):
    """The three filings per side are the bound on every stall: an adjourned case uses one, like any other. (The
    auditor's version adjourned three times; now the second and third outage-only cases are dismissed.)"""
    open_deal(env, GPT, release=60 * 24)
    for i in range(3):
        call(env, "file_case", 0, GPT_CID, GPT.tx, "", who="buyer", value=BOND)
        verify(env, i, case=GPT, receipt_status=503)
        at(env, 90)
        assert call(env, "expire", i)["outcome"] == ("ADJOURNED" if i == 0 else "DISMISSED")
        at(env, 1)
    assert env.c.get_deal(0)["filed"]["BUYER"] == 3
    env.vm.sender, env.vm.value = env.acc["buyer"], BOND
    with env.vm.expect_revert("buyer has filed its maximum number of cases"):
        env.c.file_case(0, GPT_CID, GPT.tx, "")
    env.vm.value = 0


def test_kill_two_missing_with_two_failing_rpcs_is_still_proof(env):
    """As seen live: publicnode answers 403 for an unknown transaction, another RPC rate-limits, two say null. Two
    "no such transaction" answers with none returning it are proof (at the transaction check)."""
    open_deal(env)
    call(env, "file_case", 0, DS_CID, BOGUS_TX, "", who="buyer", value=BOND)
    r = verify(env, 0, rpcs=[(200, NULL_RECEIPT), (429, b"rate limited"), (200, NULL_RECEIPT), (403, b'{"error":"archive"}')])
    assert r["code"] == "NE_RECEIPT" and r["detail"].startswith("2 RPCs")


def test_kill_two_missing_receipts_with_two_failing_rpcs_is_still_proof(env):
    """The same quorum at the receipt step: the transaction is known and was sent to the audit contract, but it was
    never mined (no receipt from two RPCs, none returning one)."""
    open_deal(env)
    call(env, "file_case", 0, DS_CID, BOGUS_TX, "", who="buyer", value=BOND)
    pending = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"hash": BOGUS_TX, "to": KBF, "blockNumber": None}}).encode()
    r = verify(env, 0, rpcs=[(200, NULL_RECEIPT), (429, b"rate limited"), (200, NULL_RECEIPT), (403, b'{"error":"archive"}')],
               txs=[(200, pending)] * 4 + [None])
    assert r["code"] == "NE_RECEIPT" and r["detail"].startswith("2 RPCs")


def test_kill_adjournment_never_shortens_a_long_release_window(env):
    open_deal(env, release=60 * 24)
    rel = env.c.get_deal(0)["release_at"]
    file_case(env)
    verify(env, receipt_status=503)
    at(env, 90)
    assert call(env, "expire", 0)["outcome"] == "ADJOURNED"
    assert env.c.get_deal(0)["release_at"] == rel


def test_kill_seller_dismissal_never_shortens_a_long_release_window(env):
    open_deal(env, GPT, release=60 * 24)
    rel = env.c.get_deal(0)["release_at"]
    call(env, "file_case", 0, GPT_CID, BOGUS_TX, "", who="seller", value=BOND)
    assert verify(env, 0, case=GPT, receipt=NULL_RECEIPT)["code"] == "NE_RECEIPT"
    assert env.c.get_deal(0)["release_at"] == rel


# ------------------------------------------------------------------ the engine pieces


def test_keccak256_matches_the_on_chain_model_hashes(E):
    assert E.keccak256_hex(b"") == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
    assert E.keccak256_hex(b"abc") == "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45"
    for case in (DS, GEM, GPT):
        assert E.keccak256_hex(case.model.encode()) == E.parse_receipt(case.receipt, case.tx, case.cid)["model_hash"]
    for n in (135, 136, 137, 272):  # around the 136-byte block size
        assert len(E.keccak256_hex(b"a" * n)) == 64
    assert E.keccak256_hex(b"a" * 136) == "a6c4d403279fe3e0af03729caada8374b5ca54d8065329a3ebcaeb4b60aa386e"


def test_tx_kind(E):
    assert E.tx_kind(tx_answer((200, DS.receipt))[1], DS.tx) == ("tx", KBF)
    assert E.tx_kind(NULL_TX, DS.tx) == ("missing", "")
    for b in (b"<html>", b'{"jsonrpc":"2.0","id":1,"error":{"code":-32005}}', b'{"result":null}', tx_answer((200, DS.receipt))[1]):
        assert E.tx_kind(b, GPT.tx if b.startswith(b'{"jsonrpc": "2.0"') else DS.tx)[0] == "other"
    created = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"hash": DS.tx, "to": None}}).encode()
    assert E.tx_kind(created, DS.tx) == ("tx", "")


def test_audit_tx_check_quorum(E):
    def post(answers):
        it = dict(zip(RPCS, answers))

        def f(url, body):
            a = it.get(url)
            if a is None:
                raise OSError("down")
            return a
        return f
    ok = tx_answer((200, DS.receipt))
    other = tx_answer((200, DS.receipt), to=ATTACKER)
    assert E.audit_tx_check(post([ok, ok, None, None]), DS.tx) == {"code": ""}
    assert E.audit_tx_check(post([other, other, ok, None]), DS.tx)["code"] == "NE_NOT_AUDIT_TX"
    assert E.audit_tx_check(post([other, other, ok, ok]), DS.tx) is None  # two answers each: no agreement
    assert E.audit_tx_check(post([other, ok, ok, ok]), DS.tx) == {"code": ""}
    assert E.audit_tx_check(post([ok, None, None, None]), DS.tx) is None
    assert E.audit_tx_check(post([(200, NULL_TX), (200, NULL_TX), ok, None]), DS.tx) is None  # a lagging pair never outvotes it
    assert E.audit_tx_check(post([(200, NULL_TX), (200, NULL_TX), None, None]), DS.tx)["code"] == "NE_RECEIPT"
    huge = (200, b" " * (E.MAX_TX_ANSWER + 1) + ok[1])
    assert E.audit_tx_check(post([huge, huge, ok, None]), DS.tx) is None


def test_live_rpc_behaviour_for_an_unknown_transaction_still_proves_it_missing(env):
    """Third audit L3, as measured on 8 Dec 2026 from a browser: publicnode answers HTTP 403 ("archive requests require
    a personal token") for a transaction it does not know, 1rpc sometimes answers 410, and the other three answer
    null. That is still two or more "no such transaction" answers with none returning it: dismissed."""
    open_deal(env)
    call(env, "file_case", 0, DS_CID, BOGUS_TX, "", who="buyer", value=BOND)
    archive = (403, b'{"jsonrpc":"2.0","error":{"code":-32602,"message":"Archive requests require a personal token"},"id":1}')
    gone = (410, b'{"error":"This endpoint has been discontinued."}')
    r = verify(env, 0, rpcs=[(200, NULL_RECEIPT), gone, (200, NULL_RECEIPT), archive, (200, NULL_RECEIPT)])
    assert r["code"] == "NE_RECEIPT" and r["detail"].startswith("3 RPCs")


def test_decision_text_is_plain_words_for_every_dismissal(E):
    """Third audit L5: the decision view no longer shows raw codes such as NE_NOT_QUESTIONS; every dismissal code has
    plain words (the code stays in the case record)."""
    assert set(E.NE_CODES) | {"UNVERIFIED"} == set(E.DISMISSED_WORDS)
    deal = {"id": 0, "model": "m", "epoch": 34, "peer_sha256": "ab" * 32, "paid": [], "state": "OPEN"}
    for code in E.DISMISSED_WORDS:
        why = E.internet_court_decision(deal, {"id": 1, "state": "DISMISSED", "outcome": code})["reasoning"]
        assert "NE_" not in why and "UNVERIFIED" not in why and why.startswith("Case dismissed: ")
    why = E.internet_court_decision(deal, {"id": 1, "state": "DISMISSED", "outcome": "NE_NOT_QUESTIONS"})["reasoning"]
    assert "word-count or echo check" in why


def test_one_missing_receipt_is_not_proof_once_the_transaction_is_known(env):
    """The second audit's A2 rule at the receipt step: the transaction is known and was sent to the audit contract, one
    RPC has no receipt for it and the others fail. That is not proof the record does not exist: no ruling."""
    open_deal(env)
    file_case(env)
    r = verify(env, rpcs=[(200, NULL_RECEIPT)] + [(503, b"busy")] * (len(RPCS) - 1),
               txs=[tx_answer((200, DS.receipt))] * len(RPCS))
    assert r["code"] == "F_RECEIPT"
