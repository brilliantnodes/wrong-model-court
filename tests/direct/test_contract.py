"""The contract in genlayer-test direct mode: the demonstration escrow, filing, verification, hearings on real (redacted)
AntSeed evidence with gateways and Base mocked, payouts, the hearing window, dismissals and withdrawals. The money
invariant (paid in = held + credited + withdrawn) is checked after every call."""
import hashlib
import json

import pytest

from .common import *  # noqa: F401,F403

THREE = {DS_BISMUTH, DS_PION, DS_OPHIO}


# ------------------------------------------------------------------ deals


def test_open_deal_records_terms(env):
    d = open_deal(env)
    g = env.c.get_deal(d)
    assert g["buyer"] == env.hex["buyer"] and g["seller"] == env.hex["seller"] and g["peer_sha256"] == DS.peer_sha
    assert "peer" not in g and P472 not in json.dumps(g)  # the peer id itself is never stored
    assert g["model"] == "deepseek-v4-pro" and g["epoch"] == 34 and g["amount"] == str(PRICE) and g["bond"] == str(BOND)
    assert g["state"] == "OPEN" and g["release_at"] - g["opened_at"] == 60 * 24
    assert g["terms"]["trust_level"] == "Adjudicated" and "split" in g["terms"]["fallback"]
    assert env.c.totals()["held"] == str(PRICE)


@pytest.mark.parametrize("args,value,msg", [
    (lambda e: [e.hex["seller"], DS.peer_sha, "deepseek-v4-pro", 34, 60, BOND], 0, "send the payment"),
    (lambda e: ["not-an-address", DS.peer_sha, "deepseek-v4-pro", 34, 60, BOND], PRICE, "seller must be an address"),
    (lambda e: [e.hex["buyer"], DS.peer_sha, "deepseek-v4-pro", 34, 60, BOND], PRICE, "must differ"),
    (lambda e: [e.hex["seller"], P472, "deepseek-v4-pro", 34, 60, BOND], PRICE, "peer_sha256"),
    (lambda e: [e.hex["seller"], DS.peer_sha.upper(), "deepseek-v4-pro", 34, 60, BOND], PRICE, "peer_sha256"),
    (lambda e: [e.hex["seller"], DS.peer_sha, "DeepSeek V4", 34, 60, BOND], PRICE, "model"),
    (lambda e: [e.hex["seller"], DS.peer_sha, "deepseek-v4-pro", 0, 60, BOND], PRICE, "epoch"),
    (lambda e: [e.hex["seller"], DS.peer_sha, "deepseek-v4-pro", True, 60, BOND], PRICE, "epoch"),
    (lambda e: [e.hex["seller"], DS.peer_sha, "deepseek-v4-pro", 34, 0, BOND], PRICE, "release_minutes"),
    (lambda e: [e.hex["seller"], DS.peer_sha, "deepseek-v4-pro", 34, 10**9, BOND], PRICE, "release_minutes"),
    (lambda e: [e.hex["seller"], DS.peer_sha, "deepseek-v4-pro", 34, 60, 0], PRICE, "bond"),
    (lambda e: [e.hex["seller"], DS.peer_sha, "deepseek-v4-pro", 34, 60, PRICE // 10 - 1], PRICE, "bond"),
])
def test_open_deal_refusals(env, args, value, msg):
    env.vm.sender = env.acc["buyer"]
    env.vm.value = value
    with env.vm.expect_revert(msg):
        env.c.open_deal(*args(env))
    env.vm.value = 0


def test_minimum_bond_is_a_tenth_of_the_price(env):
    open_deal(env, bond=PRICE // 10)
    assert env.c.get_deal(0)["bond"] == str(PRICE // 10)
    open_deal(env, price=5, bond=1)  # at least 1 wei on tiny prices


def test_release_after_time_pays_the_seller(env):
    open_deal(env, release=60)
    with env.vm.expect_revert("has not come"):
        call(env, "release", 0)
    at(env, 60)
    assert call(env, "release", 0)["state"] == "RELEASED"
    assert env.c.credit_of(env.hex["seller"]) == str(PRICE)
    with env.vm.expect_revert("RELEASED"):
        call(env, "release", 0)


def test_refund_only_by_the_seller(env):
    open_deal(env)
    with env.vm.expect_revert("only the seller"):
        call(env, "refund", 0, who="buyer")
    assert call(env, "refund", 0, who="seller")["state"] == "REFUNDED"
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE)


def test_no_release_or_refund_while_a_case_is_open(env):
    """M5: paying out during a dispute would pay twice."""
    open_deal(env, release=60)
    file_case(env)
    at(env, 90)
    with env.vm.expect_revert("DISPUTED"):
        call(env, "release", 0)
    with env.vm.expect_revert("DISPUTED"):
        call(env, "refund", 0, who="seller")


def test_unknown_deal_and_case(env):
    for fn in ("release", "refund", "get_deal"):
        with env.vm.expect_revert("no such deal"):
            getattr(env.c, fn)(7)
    for fn in ("verify", "hear", "expire", "get_case", "internet_court_summary"):
        with env.vm.expect_revert("no such case"):
            getattr(env.c, fn)(0)


# ------------------------------------------------------------------ filing


def test_buyer_files(env):
    open_deal(env)
    i = file_case(env)
    c = env.c.get_case(i)
    assert c["role"] == "BUYER" and c["cid"] == DS_CID and c["tx"] == DS.tx and c["state"] == "FILED" and c["bond"] == str(BOND)
    assert c["deadline"] - c["filed_at"] == 60
    assert env.c.get_deal(0)["state"] == "DISPUTED" and env.c.totals()["held"] == str(PRICE + BOND)


def test_seller_files_to_be_cleared(env):
    open_deal(env)
    assert env.c.get_case(file_case(env, who="seller"))["role"] == "SELLER"


@pytest.mark.parametrize("who,bond,cid,tx,mirror,msg", [
    ("stranger", BOND, DS_CID, DS.tx, "", "only the deal's buyer or seller"),
    ("buyer", BOND - 1, DS_CID, DS.tx, "", "exactly the bond"),
    ("buyer", 0, DS_CID, DS.tx, "", "exactly the bond"),
    ("buyer", BOND, "Qm123", DS.tx, "", "cid"),
    ("buyer", BOND, DS_CID, DS.tx[:-2], "", "base_tx"),
    ("buyer", BOND, DS_CID, DS.tx, "http://x.org/", "mirror"),
])
def test_file_case_refusals(env, who, bond, cid, tx, mirror, msg):
    open_deal(env)
    env.vm.sender = env.acc[who]
    env.vm.value = bond
    with env.vm.expect_revert(msg):
        env.c.file_case(0, cid, tx, mirror)
    env.vm.value = 0


def test_buyer_cannot_file_after_release_time_but_seller_can(env):
    open_deal(env, release=60)
    at(env, 61)
    env.vm.sender, env.vm.value = env.acc["buyer"], BOND
    with env.vm.expect_revert("time to file has passed"):
        env.c.file_case(0, DS_CID, DS.tx, "")
    env.vm.value = 0
    file_case(env, who="seller")


def test_one_case_at_a_time(env):
    open_deal(env)
    file_case(env)
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("DISPUTED"):
        env.c.file_case(0, DS_CID, DS.tx, "")
    env.vm.value = 0


def test_hear_needs_verification_first(env):
    open_deal(env)
    file_case(env)
    serve(env, DS, rulings(24))
    with env.vm.expect_revert("call verify first"):
        call(env, "hear", 0)


# ------------------------------------------------------------------ verification and hearings on real evidence


def test_verify_opens_the_hearing_window(env):
    open_deal(env)
    file_case(env)
    at(env, 10)
    r = verify(env)
    c = env.c.get_case(0)
    assert r["decision"] == "VERIFIED" and c["state"] == "VERIFIED" and c["deadline"] == c["verified"]["at"] + 60
    assert c["verified"]["anchor"]["block"] == 65796806 and c["verified"]["facts"]["h"] == 24
    assert c["verified"]["facts"]["peer"] == "472f6914"


def test_borderline_diff_overturned_pays_the_seller(env):
    open_deal(env)
    file_case(env)
    r = hear(env, model=rulings(24, THREE, "BOTH_DEFENSIBLE"))
    assert r["decision"] == "RULED" and r["code"] == "OVERTURNED" and r["rerun"]["k"] == 3
    assert env.c.get_deal(0)["state"] == "PAID"
    assert env.c.credit_of(env.hex["seller"]) == str(PRICE + BOND)  # the buyer filed and lost: its bond goes to the seller
    assert env.c.credit_of(env.hex["buyer"]) == "0"
    c = env.c.get_case(0)
    assert c["state"] == "CLOSED" and c["outcome"] == "OVERTURNED" and len(c["ruling"]["struck_ids"]) == 3
    assert c["ruling"]["anchor"]["block"] == 65796806 and c["ruling"]["facts"]["h"] == 24


def test_borderline_diff_upheld_refunds_the_buyer(env):
    open_deal(env)
    file_case(env)
    r = hear(env, model=rulings(24))
    assert r["code"] == "UPHELD" and env.c.get_deal(0)["state"] == "REFUNDED"
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE + BOND)


def test_knife_edge_is_inconclusive_and_splits(env):
    open_deal(env, price=PRICE + 1)
    file_case(env)
    r = hear(env, model=rulings(24, {DS_BISMUTH}, "UNIT_OR_FORMAT"))
    assert r["code"] == "INCONCLUSIVE" and env.c.get_deal(0)["state"] == "SPLIT"
    half = (PRICE + 1) // 2
    assert env.c.credit_of(env.hex["seller"]) == str(half)
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE + 1 - half + BOND)  # the odd wei and the bond go back to the buyer


def test_seller_filing_and_winning_gets_the_bond_back(env):
    open_deal(env)
    file_case(env, who="seller")
    hear(env, model=rulings(24, THREE))
    assert env.c.credit_of(env.hex["seller"]) == str(PRICE + BOND)


def test_seller_filing_and_losing_pays_the_bond_to_the_buyer(env):
    open_deal(env)
    file_case(env, who="seller")
    hear(env, model=rulings(24))
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE + BOND) and env.c.credit_of(env.hex["seller"]) == "0"


def test_clear_diff_upheld_by_code_at_verification(env):
    open_deal(env, GPT)
    file_case(env, case=GPT)
    r = verify(env, case=GPT)  # no model mock: a model call would fail
    assert r["outcome"] == "UPHELD" and r["by_code"] is True
    c = env.c.get_case(0)
    assert c["state"] == "CLOSED" and c["ruling"]["by_code"] is True and c["ruling"]["struck"] == []
    assert env.c.get_deal(0)["state"] == "REFUNDED"


def test_token_check_diff_is_dismissed_and_the_deal_reopens(env):
    open_deal(env, GEM)
    file_case(env, case=GEM)
    r = verify(env, case=GEM)
    assert r["decision"] == "NOT_ELIGIBLE" and r["code"] == "NE_NOT_QUESTIONS"
    assert env.c.get_case(0)["state"] == "DISMISSED" and env.c.get_deal(0)["state"] == "OPEN"
    assert env.c.credit_of(env.hex["seller"]) == str(BOND)  # a filing that could have been checked first costs the bond


def test_same_verdict_is_dismissed(env):
    open_deal(env, GPT_SAME)
    file_case(env, case=GPT_SAME)
    assert verify(env, case=GPT_SAME)["code"] == "NE_NOT_DIFF"


def test_buyer_dismissal_keeps_the_release_time(env):
    open_deal(env, GEM, release=30)
    file_case(env, case=GEM)
    at(env, 20)
    verify(env, case=GEM)
    d = env.c.get_deal(0)
    assert d["state"] == "OPEN" and d["release_at"] == d["opened_at"] + 30
    at(env, 10)
    assert call(env, "release", 0)["state"] == "RELEASED"


def test_max_cases_per_side(env):
    open_deal(env, GEM)
    for _ in range(3):
        file_case(env, case=GEM)
        verify(env, int(env.c.totals()["cases"]) - 1, case=GEM)
    env.vm.sender, env.vm.value = env.acc["buyer"], BOND
    with env.vm.expect_revert("buyer has filed its maximum number of cases"):
        env.c.file_case(0, GEM_CID, GEM.tx, "")
    env.vm.value = 0
    # the seller still has its own three
    for _ in range(3):
        file_case(env, case=GEM, who="seller")
        verify(env, int(env.c.totals()["cases"]) - 1, case=GEM)
        at(env, 60)  # after each dismissed seller case the next hour is the buyer's
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("seller has filed its maximum number of cases"):
        env.c.file_case(0, GEM_CID, GEM.tx, "")
    env.vm.value = 0
    assert env.c.get_deal(0)["filed"] == {"BUYER": 3, "SELLER": 3}


def test_seller_cannot_lock_the_buyer_out_with_three_bogus_cases(env):
    """N1 (the auditor's attack, now failing as it should): the seller files three cases citing a transaction that
    does not exist and gets each dismissed at once. The buyer can still file, files the real clear audit and is
    refunded in full; the seller loses its three bonds and gets nothing."""
    open_deal(env, GPT, release=60 * 24)
    for i in range(3):
        call(env, "file_case", 0, GPT_CID, BOGUS_TX, "", who="seller", value=BOND)
        assert verify(env, i, case=GPT, receipt=NULL_RECEIPT)["code"] == "NE_RECEIPT"
        at(env, 60)  # after each dismissed seller case the next hour is the buyer's
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("seller has filed its maximum number of cases"):
        env.c.file_case(0, GPT_CID, BOGUS_TX, "")
    env.vm.value = 0
    file_case(env, case=GPT)
    assert verify(env, 3, case=GPT)["outcome"] == "UPHELD"
    assert env.c.credit_of(env.hex["seller"]) == "0"
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE + 3 * BOND + BOND)


def test_three_bogus_seller_cases_at_the_minimum_bond_still_leave_the_buyer_a_filing(env):
    """The cheapest version of N1 (bond 10% of the price), filed just before release time: after the third
    dismissal the buyer still has an hour and its own three filings."""
    bond = PRICE // 10
    open_deal(env, GPT, release=60, bond=bond)
    at(env, 55)
    for i in range(3):
        call(env, "file_case", 0, GPT_CID, BOGUS_TX, "", who="seller", value=bond)
        verify(env, i, case=GPT, receipt=NULL_RECEIPT)
        if i < 2:
            at(env, 60)  # the seller refiles as soon as the buyer's hour is over
    d = env.c.get_deal(0)
    assert d["state"] == "OPEN" and d["release_at"] >= env.c.get_case(2)["closed_at"] + 60
    with env.vm.expect_revert("release time has not come"):
        call(env, "release", 0)
    file_case(env, case=GPT, bond=bond)
    assert verify(env, 3, case=GPT)["outcome"] == "UPHELD"
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE + 4 * bond) and env.c.credit_of(env.hex["seller"]) == "0"


def test_case_for_the_wrong_seller(env):
    call(env, "open_deal", env.hex["seller"], peer_sha(P4AE), "deepseek-v4-pro", 34, 600, BOND, who="buyer", value=PRICE)
    file_case(env)
    assert verify(env)["code"] == "NE_NO_SELLER"


def test_case_for_the_wrong_epoch(env):
    open_deal(env, epoch=33)
    file_case(env)
    assert verify(env)["code"] == "NE_EPOCH"


def test_case_citing_another_audits_transaction(env):
    open_deal(env)
    file_case(env, tx=GPT.tx)
    assert verify(env, receipt=GPT.receipt)["code"] == "NE_CID"  # that transaction published another CID


def test_rpc_answering_for_another_transaction(env):
    open_deal(env)
    file_case(env, tx=GPT.tx)
    assert verify(env, receipt=DS.receipt)["code"] == "F_RECEIPT"  # no RPC answered for this transaction: no ruling


def test_case_whose_receipt_names_another_cid(env):
    open_deal(env)
    file_case(env, cid=GPT_CID)
    assert verify(env)["code"] == "NE_CID"


def test_summary_with_the_wrong_model_hash_is_not_eligible(env):
    """M5: the summary must be this audit's (its modelHash equals the on-chain event's). Here the on-chain event is
    for the deal's model and anchors the summary's bytes, but the summary names another model hash."""
    open_deal(env)
    file_case(env)
    summ = json.loads(DS.files[DS.summary_path])
    summ["modelHash"] = "0x" + "77" * 32
    body = json.dumps(summ).encode()
    files = dict(DS.files)
    files[DS.summary_path] = body
    j = json.loads(DS.receipt)
    lg = j["result"]["logs"][0]
    lg["data"] = "0x" + hashlib.sha256(body).hexdigest() + lg["data"][66:]
    assert verify(env, receipt=json.dumps(j).encode(), files=files)["code"] == "NE_SUMMARY"


def test_audit_for_another_model_on_base_is_refused_before_any_file(env):
    """The on-chain event's model hash (keccak-256 of the service name) must be the deal's model before any file is
    fetched: here no gateway serves anything, and the case is still not eligible (not an outage)."""
    open_deal(env)
    file_case(env)
    j = json.loads(DS.receipt)
    j["result"]["logs"][0]["topics"][1] = "0x" + "77" * 32
    r = verify(env, receipt=json.dumps(j).encode(), files={})
    assert r["code"] == "NE_TARGET" and "another model" in r["detail"]


# ------------------------------------------------------------------ C1: a case that can never be heard is never a split


def test_nonexistent_base_tx_is_dismissed_not_split(env):
    """The audit's attack: a well-formed but non-existent transaction. Two RPCs say there is no such transaction, so
    verification dismisses the case and the filer's bond goes to the other side."""
    open_deal(env)
    file_case(env, tx=BOGUS_TX)
    r = verify(env, receipt=NULL_RECEIPT)
    assert r["decision"] == "NOT_ELIGIBLE" and r["code"] == "NE_RECEIPT"
    assert env.c.get_case(0)["state"] == "DISMISSED" and env.c.get_deal(0)["state"] == "OPEN"
    assert env.c.credit_of(env.hex["seller"]) == str(BOND) and env.c.credit_of(env.hex["buyer"]) == "0"


def test_file_and_wait_is_dismissed_not_split(env):
    """Nobody calls verify: after the window the case is dismissed (bond to the other side), never split."""
    open_deal(env)
    file_case(env, tx=BOGUS_TX)
    at(env, 60)
    r = call(env, "expire", 0)
    assert r["outcome"] == "DISMISSED" and "verify was never called" in r["reason"]
    assert env.c.get_deal(0)["state"] == "OPEN" and env.c.credit_of(env.hex["seller"]) == str(BOND)
    assert env.c.credit_of(env.hex["buyer"]) == "0"


def test_case_stopped_only_by_an_rpc_outage_is_adjourned_after_bounded_extensions(env):
    """N3: every recorded attempt failed to fetch: an outage, not the filer's fault. After the bounded extensions the
    case is adjourned: the bond goes back to the filer, nobody is penalised, the deal reopens."""
    open_deal(env)
    file_case(env, tx=BOGUS_TX)
    for i in range(6):
        assert verify(env, receipt_status=503)["code"] == "F_RECEIPT"
    c = env.c.get_case(0)
    assert c["extensions"] == 4 and c["deadline"] == c["filed_at"] + 60 + 4 * 30
    at(env, 60 + 4 * 30)
    r = call(env, "expire", 0)
    assert r["outcome"] == "ADJOURNED" and "F_RECEIPT" in r["reason"]
    c = env.c.get_case(0)
    assert c["state"] == "ADJOURNED" and c["bond_to"] == env.hex["buyer"]
    assert env.c.credit_of(env.hex["buyer"]) == str(BOND) and env.c.credit_of(env.hex["seller"]) == "0"
    assert env.c.get_deal(0)["state"] == "OPEN"


def test_unverified_case_with_no_attempt_is_still_dismissed(env):
    """Nobody called verify: no outage on record, so the filer loses the bond (as before)."""
    open_deal(env)
    file_case(env)
    at(env, 60)
    r = call(env, "expire", 0)
    assert r["outcome"] == "DISMISSED" and env.c.credit_of(env.hex["seller"]) == str(BOND)


def test_outage_never_costs_an_honest_buyer_the_refund(env):
    """The auditor's N3 proof, now failing as it should: the buyer files the clear audit 10 minutes before release
    time; the RPCs answer 503 for three hours. The case is adjourned (bond back), the buyer gets an hour to file
    again, refiles and is refunded by code."""
    open_deal(env, GPT, release=60)
    at(env, 50)
    file_case(env, case=GPT)
    for _ in range(5):
        assert verify(env, 0, case=GPT, receipt_status=503)["code"] == "F_RECEIPT"
    at(env, 60 + 4 * 30)
    assert call(env, "expire", 0)["outcome"] == "ADJOURNED"
    d = env.c.get_deal(0)
    assert d["release_at"] >= env.c.get_case(0)["closed_at"] + 60
    with env.vm.expect_revert("release time has not come"):
        call(env, "release", 0)
    file_case(env, case=GPT)
    assert verify(env, 1, case=GPT)["outcome"] == "UPHELD"
    assert env.c.credit_of(env.hex["buyer"]) == str(BOND + PRICE + BOND) and env.c.credit_of(env.hex["seller"]) == "0"


def test_outage_mixed_with_a_real_answer_is_not_an_adjournment(env):
    """Only an all-outage record adjourns: one fetch failure then nothing more recorded is still an outage, but a
    record with an answer the court could act on is not (a NOT_ELIGIBLE dismisses at once anyway)."""
    open_deal(env)
    file_case(env)
    assert verify(env, receipt_status=503)["code"] == "F_RECEIPT"
    serve(env, DS, rulings(24))
    assert call(env, "verify", 0)["decision"] == "VERIFIED"
    # hearing phase: one model failure on record, then the window closes: the split (the jury never ruled)
    serve(env, DS, "not json at all")
    assert call(env, "hear", 0)["code"] == "M_SCHEMA"
    serve(env, DS, rulings(24), receipt_status=503)
    assert call(env, "hear", 0)["code"] == "F_RECEIPT"
    at(env, 200)
    assert call(env, "expire", 0)["outcome"] == "INCONCLUSIVE"


def test_hearing_stopped_only_by_outages_splits_after_the_window(env):
    """Third audit L2: adjournment is only for cases whose records were never checked. Once verified, a hearing window
    with no ruling ends in the split whatever the reason (here two gateway or RPC outages, each extending the window):
    one recorded outage can no longer turn a disagreeing jury into a fresh start."""
    open_deal(env)
    file_case(env)
    serve(env, DS)
    assert call(env, "verify", 0)["decision"] == "VERIFIED"
    for _ in range(2):
        serve(env, DS, rulings(24), receipt_status=503)
        assert call(env, "hear", 0)["code"] == "F_RECEIPT"
    at(env, 60 + 2 * 30)
    r = call(env, "expire", 0)
    assert r["outcome"] == "INCONCLUSIVE" and env.c.get_deal(0)["state"] == "SPLIT"
    assert env.c.credit_of(env.hex["buyer"]) == str(PRICE // 2 + BOND) and env.c.credit_of(env.hex["seller"]) == str(PRICE // 2)


def test_wrong_publication_from_one_gateway_does_not_stop_an_honest_filer(env):
    """N7: publication.json is not hash-checked. One gateway serves a parseable but wrong copy (another summary path);
    the court tries the other gateways' copies and verifies with the right one."""
    open_deal(env, GPT, release=60 * 24)
    file_case(env, case=GPT)
    pub = json.loads(GPT.files["publication.json"])
    pub["evidencePath"] = "submissions/0x00/elsewhere.json"
    files = dict(GPT.files)
    files["publication.json"] = json.dumps(pub).encode()
    good = "https://ipfs.filebase.io/ipfs/" + GPT.cid + "/"
    extra = [("^" + (good + p).replace(".", r"\.") + "$", {"status": 200, "body": b}) for p, b in GPT.files.items()]
    assert verify(env, 0, case=GPT, files=files, extra=extra)["outcome"] == "UPHELD"


def test_wrong_publication_on_every_gateway_is_an_outage_and_is_adjourned(env):
    """The same wrong copy everywhere: F_SUMMARY each time; after the window the case is adjourned, the bond returned."""
    open_deal(env, GPT, release=60 * 24)
    file_case(env, case=GPT)
    pub = json.loads(GPT.files["publication.json"])
    pub["evidencePath"] = "submissions/0x00/elsewhere.json"
    files = dict(GPT.files)
    files["publication.json"] = json.dumps(pub).encode()
    for _ in range(5):
        assert verify(env, 0, case=GPT, files=files)["code"] == "F_SUMMARY"
    at(env, 60 + 4 * 30)
    assert call(env, "expire", 0)["outcome"] == "ADJOURNED"
    assert env.c.credit_of(env.hex["buyer"]) == str(BOND) and env.c.credit_of(env.hex["seller"]) == "0"


def test_two_lagging_rpcs_listed_first_do_not_dismiss_a_real_audit(env):
    """N8 through the contract: RPCs 1 and 2 say "no such transaction", 3 and 4 return the receipt: verified (here
    upheld by code), not dismissed."""
    open_deal(env, GPT)
    file_case(env, case=GPT)
    r = verify(env, 0, case=GPT, rpcs=[(200, NULL_RECEIPT), (200, NULL_RECEIPT), (200, GPT.receipt), (200, GPT.receipt)])
    assert r["outcome"] == "UPHELD" and env.c.credit_of(env.hex["seller"]) == "0"


def test_verify_extensions_do_not_eat_into_the_hearing(env):
    """A5: extensions used in the verification window are reset when the hearing window opens (the hearing still
    gets its own bounded extensions)."""
    open_deal(env)
    file_case(env)
    for _ in range(4):
        assert verify(env, receipt_status=503)["code"] == "F_RECEIPT"
    assert env.c.get_case(0)["extensions"] == 4
    serve(env, DS)
    assert call(env, "verify", 0)["decision"] == "VERIFIED"
    c = env.c.get_case(0)
    assert c["extensions"] == 0
    serve(env, DS, rulings(24), receipt_status=503)
    assert call(env, "hear", 0)["code"] == "F_RECEIPT"
    c2 = env.c.get_case(0)
    assert c2["extensions"] == 1 and c2["deadline"] == c["deadline"] + 30


def test_hearing_refuses_evidence_that_differs_from_what_was_verified(env):
    """A9: the hearing gathers the evidence again; if it differs from the verified anchor (here the receipt's block),
    no ruling (F_RECHECK), even though the model would rule."""
    open_deal(env)
    file_case(env)
    serve(env, DS)
    assert call(env, "verify", 0)["decision"] == "VERIFIED"
    j = json.loads(DS.receipt)
    j["result"]["blockNumber"] = hex(int(j["result"]["blockNumber"], 16) + 1)
    serve(env, DS, rulings(24), receipt=json.dumps(j).encode())
    r = call(env, "hear", 0)
    assert r["decision"] == "NO_RULING" and r["code"] == "F_RECHECK"
    assert env.c.get_case(0)["state"] == "VERIFIED"


def test_hearing_never_passes_through_a_not_eligible_answer(env):
    """A16: if the evidence no longer verifies at the hearing (the RPCs now report no such transaction), the hearing
    gives no ruling (F_RECHECK), never a NOT_ELIGIBLE that would bypass verification."""
    open_deal(env)
    file_case(env)
    serve(env, DS)
    assert call(env, "verify", 0)["decision"] == "VERIFIED"
    serve(env, DS, rulings(24), receipt=NULL_RECEIPT)
    r = call(env, "hear", 0)
    assert r["decision"] == "NO_RULING" and r["code"] == "F_RECHECK"


def test_seller_cannot_preempt_a_winning_refund_with_a_bogus_case(env):
    """The seller files a bogus case to block the buyer: it is dismissed, the buyer gets the bond and a fresh window,
    files the real (clear) audit and is refunded in full."""
    open_deal(env, GPT, release=60)
    file_case(env, case=GPT, who="seller", tx=BOGUS_TX)
    at(env, 60)
    call(env, "expire", 0)
    assert env.c.get_case(0)["state"] == "DISMISSED" and env.c.credit_of(env.hex["buyer"]) == str(BOND)
    assert env.c.get_deal(0)["release_at"] >= env.c.get_case(0)["closed_at"] + 60
    file_case(env, case=GPT)
    assert verify(env, 1, case=GPT)["outcome"] == "UPHELD"
    assert env.c.credit_of(env.hex["buyer"]) == str(BOND + PRICE + BOND)


def test_seller_cannot_run_out_the_buyers_window(env):
    """H4: one minute before release the seller files an ineligible case; after its dismissal the buyer still has at
    least an hour to file, and the seller cannot release meanwhile."""
    open_deal(env, GPT, release=60)
    at(env, 59)
    call(env, "file_case", 0, GEM_CID, GEM.tx, "", who="seller", value=BOND)
    at(env, 2)
    assert verify(env, 0, case=GEM)["decision"] == "NOT_ELIGIBLE"
    with env.vm.expect_revert("has not come"):
        call(env, "release", 0)
    file_case(env, case=GPT)
    assert verify(env, 1, case=GPT)["outcome"] == "UPHELD"
    assert env.c.credit_of(env.hex["buyer"]) == str(BOND + PRICE + BOND)  # the seller's bond, the price, its own bond


# ------------------------------------------------------------------ gateways, hashes and the mirror


def test_a_lying_gateway_is_skipped_for_an_honest_one(env):
    open_deal(env)
    file_case(env)
    fake = dict(DS.files)
    tampered = DS.seller()
    tampered["result"]["matchVector"][1] = 1
    fake[DS.seller_path] = json.dumps(tampered).encode()
    honest = [("^https://dweb\\.link/ipfs/" + DS_CID + "/" + DS.seller_path.replace(".", r"\.") + "$",
               {"status": 200, "body": DS.files[DS.seller_path]})]
    r = hear(env, model=rulings(24), files=fake, extra=honest)
    assert r["code"] == "UPHELD"


def test_only_lying_gateways_give_no_ruling(env):
    open_deal(env)
    file_case(env)
    fake = dict(DS.files)
    fake[DS.seller_path] = DS.files[DS.seller_path][:-10] + b"          "
    r = verify(env, files=fake)
    assert r["decision"] == "NO_RULING" and r["code"] == "F_SELLER"
    assert env.c.get_case(0)["state"] == "FILED"


def test_summary_with_the_wrong_hash_gives_no_ruling(env):
    open_deal(env)
    file_case(env)
    fake = dict(DS.files)
    fake[DS.summary_path] = DS.files[DS.summary_path] + b" "
    assert verify(env, files=fake)["code"] == "F_SUMMARY"


def test_mirror_is_used_when_gateways_fail(env):
    open_deal(env)
    mirror = "https://w3s.link/ipfs/"
    file_case(env, mirror=mirror)
    r = hear(env, model=rulings(24, THREE), gateway=mirror)
    assert r["code"] == "OVERTURNED"


def test_filebase_is_a_built_in_gateway(env):
    open_deal(env)
    file_case(env)
    assert verify(env, gateway="https://ipfs.filebase.io/ipfs/")["decision"] == "VERIFIED"


def test_no_rpc_gives_no_ruling(env):
    open_deal(env)
    file_case(env)
    assert verify(env, receipt_status=503)["code"] == "F_RECEIPT"


def test_a_single_rpc_is_not_enough(env):
    open_deal(env)
    file_case(env)
    assert verify(env, rpcs=[None, None, (200, DS.receipt), None])["code"] == "F_RECEIPT"
    assert verify(env, rpcs=[None, (200, DS.receipt), None, (200, DS.receipt)])["decision"] == "VERIFIED"


def test_one_rpc_saying_no_such_tx_is_not_proof(env):
    open_deal(env)
    file_case(env)
    assert verify(env, rpcs=[(200, NULL_RECEIPT), None, None, None])["code"] == "F_RECEIPT"
    assert env.c.get_case(0)["state"] == "FILED"


def test_missing_publication_gives_no_ruling(env):
    open_deal(env)
    file_case(env)
    files = dict(DS.files)
    files["publication.json"] = None
    assert verify(env, files=files)["code"] == "F_PUBLICATION"


@pytest.mark.parametrize("pub", [b"not json", json.dumps({"kind": "other", "evidencePath": "x"}).encode(),
                                 json.dumps({"kind": "antseed-verifier-ipfs-publication", "evidencePath": "../../etc/passwd"}).encode()])
def test_unreadable_publication_gives_no_ruling(env, pub):
    """Never NOT_ELIGIBLE (which costs the filer the bond) on a file no hash vouches for."""
    open_deal(env)
    file_case(env)
    files = dict(DS.files)
    files["publication.json"] = pub
    assert verify(env, files=files)["code"] == "F_PUBLICATION"


def test_gateway_error_page_with_status_200_is_skipped(env):
    open_deal(env)
    file_case(env)
    files = dict(DS.files)
    files["publication.json"] = b"<html>rate limited</html>"
    honest = [("^https://ipfs\\.filebase\\.io/ipfs/" + DS_CID + "/publication\\.json$", {"status": 200, "body": DS.files["publication.json"]})]
    assert hear(env, model=rulings(24), files=files, extra=honest)["code"] == "UPHELD"


# ------------------------------------------------------------------ model failures, the window and the fallback


def test_model_gibberish_gives_no_ruling(env):
    open_deal(env)
    file_case(env)
    assert hear(env, model="I think the seller is honest")["code"] == "M_SCHEMA"
    assert env.c.get_case(0)["state"] == "VERIFIED"


def test_model_striking_too_many_gives_no_ruling(env):
    open_deal(env)
    file_case(env)
    r = hear(env, model=rulings(24, set(range(20))))
    assert r["code"] == "M_TOO_MANY" and "20 of 24" in r["detail"]


def test_failed_hearings_never_split_by_themselves(env):
    """A gateway outage is not a jury disagreement: NO_RULING leaves the case open; only the window ends it."""
    open_deal(env)
    file_case(env)
    verify(env)
    for i in range(5):
        serve(env, DS, rulings(24), receipt_status=500)
        assert call(env, "hear", 0)["decision"] == "NO_RULING"
        assert env.c.get_case(0)["state"] == "VERIFIED"
    assert env.c.get_case(0)["extensions"] == 4
    assert hear(env, model=rulings(24))["code"] == "UPHELD"


def test_model_failures_do_not_extend_the_window(env):
    open_deal(env)
    file_case(env)
    verify(env)
    deadline = env.c.get_case(0)["deadline"]
    serve(env, DS, "garbage")
    call(env, "hear", 0)
    assert env.c.get_case(0)["deadline"] == deadline


def test_expire_after_the_hearing_window_splits_a_verified_case(env):
    """A jury that never agrees (every hearing without consensus: nothing is written) still ends: the escrow splits."""
    open_deal(env)
    file_case(env)
    verify(env)
    with env.vm.expect_revert("deadline has not passed"):
        call(env, "expire", 0)
    at(env, 59)
    with env.vm.expect_revert("deadline has not passed"):
        call(env, "expire", 0)
    at(env, 1)
    r = call(env, "expire", 0)
    assert r["outcome"] == "INCONCLUSIVE" and env.c.get_deal(0)["state"] == "SPLIT"
    assert "no hearing recorded" in env.c.get_case(0)["ruling"]["fallback"]
    assert env.c.credit_of(env.hex["seller"]) == str(PRICE // 2) and env.c.credit_of(env.hex["buyer"]) == str(PRICE - PRICE // 2 + BOND)


def test_expire_records_the_real_reason(env):
    open_deal(env)
    file_case(env)
    verify(env)
    serve(env, DS, "garbage")
    call(env, "hear", 0)
    at(env, 60)
    r = call(env, "expire", 0)
    assert "1 recorded hearing(s) without a ruling, last M_SCHEMA" in r["reason"]


def test_no_hearing_after_the_window(env):
    open_deal(env)
    file_case(env)
    verify(env)
    at(env, 60)
    serve(env, DS, rulings(24))
    with env.vm.expect_revert("hearing window has closed"):
        call(env, "hear", 0)


def test_no_verification_after_its_window(env):
    open_deal(env)
    file_case(env)
    at(env, 60)
    serve(env, DS)
    with env.vm.expect_revert("verification window has closed"):
        call(env, "verify", 0)


def test_no_hearing_after_a_case_closes(env):
    open_deal(env)
    file_case(env)
    hear(env, model=rulings(24))
    for fn in ("verify", "hear", "expire"):
        with env.vm.expect_revert("CLOSED"):
            call(env, fn, 0)


# ------------------------------------------------------------------ Internet Court view, money out


def test_internet_court_summary(env):
    open_deal(env)
    file_case(env)
    assert env.c.internet_court_summary(0)["decision"] == "pending"
    hear(env, model=rulings(24))
    s = env.c.internet_court_summary(0)
    assert s["decision"] == "revoke" and s["trustLevel"] == "Adjudicated" and s["mandateId"] == "wmc-deepseek-v4-pro-epoch-34-" + DS.peer_sha[:12]
    assert s["reviewedActionIds"] == [DS_CID, DS.tx] and s["escrowEffect"]["state"] == "REFUNDED"


def test_withdraw_sends_the_credit(env):
    open_deal(env)
    file_case(env)
    hear(env, model=rulings(24))
    out = call(env, "withdraw", who="buyer")
    assert out["amount"] == str(PRICE + BOND) and env.sent == [(env.hex["buyer"], PRICE + BOND)]
    assert env.c.credit_of(env.hex["buyer"]) == "0"
    with env.vm.expect_revert("nothing to withdraw"):
        call(env, "withdraw", who="buyer")


def test_money_adds_up_across_many_deals(env):
    for k in range(5):
        open_deal(env)
    file_case(env, 0)
    file_case(env, 1, who="seller")
    file_case(env, 2)
    file_case(env, 3, tx=BOGUS_TX)
    hear(env, 0, model=rulings(24))
    hear(env, 1, model=rulings(24, THREE))
    hear(env, 2, model=rulings(24, {DS_BISMUTH}))
    verify(env, 3, receipt=NULL_RECEIPT)
    at(env, 60 * 24)
    call(env, "release", 3)
    call(env, "release", 4)
    for who in ("buyer", "seller"):
        call(env, "withdraw", who=who)
    t = balanced(env)
    assert t["held"] == "0" and t["credited"] == "0" and int(t["withdrawn"]) == 5 * PRICE + 4 * BOND


def test_rules_view(env):
    r = env.c.get_rules()
    assert r["strike_band"] == "max(2, disputed // 2)" and r["hearing_minutes"] == 60 and r["verify_minutes"] == 60
    assert r["max_strike_share"] == "0.75" and r["rpc_quorum"] == 2 and r["min_bond_percent"] == 10
    assert r["max_disputed"] == 60 and "UPHELD" in r["outcomes"] and r["kbf_audits"].startswith("0x86b9")


def test_a_diff_antseed_had_not_recorded_is_dismissed(env):
    """M2 through the contract: the cited transaction carries only the first of the two DIFF reports AntSeed needs
    (reports 1 of 2): AntSeed had not recorded the verdict, so the case is dismissed (bond to the other side)."""
    j = json.loads(DS.receipt)
    for lg in j["result"]["logs"]:
        if lg["topics"][0].startswith("0xed2e65d3"):
            d = lg["data"][2:]
            lg["data"] = "0x" + d[:192] + "%064x" % 1 + d[256:]
    open_deal(env)
    file_case(env)
    r = verify(env, receipt=json.dumps(j).encode())
    assert r["decision"] == "NOT_ELIGIBLE" and r["code"] == "NE_NOT_RECORDED"
    assert env.c.get_case(0)["state"] == "DISMISSED" and env.c.credit_of(env.hex["seller"]) == str(BOND)


def test_verified_anchor_records_antseeds_confirmation(env):
    open_deal(env)
    file_case(env)
    assert verify(env)["decision"] == "VERIFIED"
    assert env.c.get_case(0)["verified"]["anchor"]["recorded"] == "2/2"
