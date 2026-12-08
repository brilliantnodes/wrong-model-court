"""Fourth independent audit: the auditor's five kill tests for mutants that used to survive the suite (L1). They pin
the buyer's full hour after a seller dismissal and after an adjournment, and three details of the transaction check:
real-size answers are read, a non-200 answer is never proof, and a checksummed destination is accepted."""
import json

from .common import *  # noqa: F401,F403


def test_buyers_hour_after_a_seller_dismissal_lasts_the_full_hour(env):
    open_deal(env, GPT, release=60 * 24)
    call(env, "file_case", 0, GPT_CID, BOGUS_TX, "", who="seller", value=BOND)
    assert verify(env, 0, case=GPT, receipt=NULL_RECEIPT)["code"] == "NE_RECEIPT"
    at(env, 59)
    env.vm.warp(iso(env.now))
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("this hour is the buyer's"):
        env.c.file_case(0, GPT_CID, BOGUS_TX, "")
    env.vm.value = 0
    at(env, 1)
    assert call(env, "file_case", 0, GPT_CID, BOGUS_TX, "", who="seller", value=BOND)["case"] == 1


def test_buyers_hour_after_an_adjournment_lasts_the_full_hour(env):
    open_deal(env, GPT, release=60 * 24)
    call(env, "file_case", 0, GPT_CID, GPT.tx, "", who="seller", value=BOND)
    verify(env, 0, case=GPT, receipt_status=503)
    at(env, 90)
    assert call(env, "expire", 0)["outcome"] == "ADJOURNED"
    at(env, 30)
    env.vm.warp(iso(env.now))
    env.vm.sender, env.vm.value = env.acc["seller"], BOND
    with env.vm.expect_revert("this hour is the buyer's"):
        env.c.file_case(0, GPT_CID, GPT.tx, "")
    env.vm.value = 0


def test_real_size_transaction_answers_are_read(env):
    """Real answers are 1.5-1.8 KB (the live M1 transaction's is 47 KB): they must be read, not skipped."""
    open_deal(env, GPT)
    file_case(env, case=GPT)
    st, body = tx_answer((200, GPT.receipt))
    j = json.loads(body)
    j["result"]["input"] = "0x" + "ab" * 24000
    big = (200, json.dumps(j).encode())
    assert verify(env, 0, case=GPT, txs=[big] * len(RPCS))["outcome"] == "UPHELD"


def test_non_200_null_answers_are_not_proof_at_the_transaction_check(env):
    open_deal(env)
    call(env, "file_case", 0, DS_CID, BOGUS_TX, "", who="buyer", value=BOND)
    r = verify(env, 0, rpcs=[(429, NULL_RECEIPT), (429, NULL_RECEIPT), (503, b"busy"), (503, b"busy"), (503, b"busy")])
    assert r["code"] == "F_RECEIPT"


def test_checksummed_destination_is_accepted(E):
    j = json.loads(tx_answer((200, GPT.receipt))[1])
    j["result"]["to"] = "0x86B92DC48EF7c5a12de6e44409E83C8EF36657Ff"
    assert E.tx_kind(json.dumps(j).encode(), GPT.tx) == ("tx", KBF)
