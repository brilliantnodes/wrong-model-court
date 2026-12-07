"""Shared fixtures for Wrong Model Court's direct-mode tests (genlayer-test).

The evidence is real AntSeed audit data (three public IPFS publications and the Base receipts that anchor them),
redacted and re-anchored by tools/redact.py: seller and buyer peer ids are masked to their first 8 hex characters
plus zeros, node IP addresses removed, and the hash chain recomputed for the redacted files (tests/fixtures/MANIFEST.json
has the original hashes). The deal parties are test accounts. Only test GEN.

WMC_CONTRACT points the tests at another copy of the contract (for mutation runs).
"""
import copy
import gzip
import hashlib
import json
import os
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import pytest
except ImportError:  # the Studio tools import the case table without pytest
    class _NoPytest:
        @staticmethod
        def fixture(*a, **k):
            return a[0] if a and callable(a[0]) else (lambda f: f)
    pytest = _NoPytest()

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = os.environ.get("WMC_CONTRACT", str(ROOT / "contracts" / "wrong_model_court.py"))
FIX = ROOT / "tests" / "fixtures"
BEGIN = "# ==== court_engine: begin"
END = "# ==== court_engine: end ===="
PROMPT_RE = r"(?s).*one juror in an appeal court.*"
PINATA = "https://gateway.pinata.cloud/ipfs/"
DEPLOY = datetime(2026, 12, 7, 8, 0, tzinfo=timezone.utc)
G = 10**18
PRICE = 5 * G
BOND = 1 * G
RPCS = ("https://mainnet.base.org", "https://1rpc.io/base", "https://base.drpc.org", "https://base-rpc.publicnode.com",
        "https://gateway.tenderly.co/public/base")
NULL_RECEIPT = b'{"jsonrpc":"2.0","id":1,"result":null}'
NULL_TX = NULL_RECEIPT  # eth_getTransactionByHash for an unknown transaction answers the same way
KBF = "0x86b92dc48ef7c5a12de6e44409e83c8ef36657ff"
BOGUS_TX = "0x" + "ab" * 32


def peer_sha(peer: str) -> str:
    return hashlib.sha256(peer.lower().encode()).hexdigest()


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S.000000Z")


def engine_namespace(path: str = CONTRACT) -> types.SimpleNamespace:
    src = Path(path).read_text()
    block = src[src.index(BEGIN):src.index(END) + len(END)]
    ns = {"__name__": "court_engine_block"}
    exec(compile(block, path + ":engine", "exec"), ns)
    return types.SimpleNamespace(**ns)


def raw(rel: str) -> bytes:
    p = FIX / rel
    if p.exists():
        return p.read_bytes()
    return gzip.decompress((FIX / (rel + ".gz")).read_bytes())


class Case:
    """One real audit result: where its files live and what they hold."""

    def __init__(self, key, cid, tx, peer, model, summary_path, seller_path):
        self.key, self.cid, self.tx, self.peer, self.model = key, cid, tx, peer, model
        self.summary_path, self.seller_path = summary_path, seller_path
        self.peer_sha = peer_sha(peer)

    @property
    def files(self) -> dict:
        return {"publication.json": raw(f"{self.cid}/publication.json"),
                self.summary_path: raw(f"{self.cid}/{self.summary_path}"),
                self.seller_path: raw(f"{self.cid}/{self.seller_path}")}

    @property
    def receipt(self) -> bytes:
        return raw(f"base/receipt-{self.tx}.json")

    def summary(self) -> dict:
        return json.loads(raw(f"{self.cid}/{self.summary_path}"))

    def seller(self) -> dict:
        return json.loads(raw(f"{self.cid}/{self.seller_path}"))


DS_CID = "bafybeiarrgylxxcdizxbrnrwewattjktd5yohxc3ujzkmb26cyabutdtvm"
GEM_CID = "bafybeiacgprzxycsemgsug5b54j3mo2rqsstadv7v7ecwzdb74w7donyfq"
GPT_CID = "bafybeig3pvvowkbektg3kzrgyh57tql4irrx476fet5gw2hunly7afjjse"
P472 = "472f6914" + "0" * 32
P4AE = "4ae1f7ab" + "0" * 32
P7E9 = "7e990549" + "0" * 32

# DS: a borderline DIFF from the question test (24 of 120 mismatched, p 0.0187 against alpha 0.05)
DS = Case("ds", DS_CID, "0xe2702e00638940ba39f586b0400436732a7b8358b27c80a343f5dca1e1c59c62", P472, "deepseek-v4-pro",
          "submissions/0xc842d97e9e0060f617849924d5d2054f75092937bdc194ec9ae3dd9ad4102f5c/deepseek-v4-pro.evidence.json",
          f"epochs/34/deepseek-v4-pro/audits/0x6b6d047cf0f5732683f553d9470c53782b2931a88ea6ec6039fcf4bc9678e1ee/sellers/{P472}/evidence.json")
# GEM: a DIFF raised by the tokenizer pre-check (the questions said SAME): not eligible
GEM = Case("gem", GEM_CID, "0x94663ff58c7de2b9e8d1ce8243ae444bc69582678be56f734bba3ccd3da8c111", P472, "gemini-4-neon",
           "submissions/0xc71502a754eac40311ae5fa53e5fb85132931466779337e74e357c63f3951769/gemini-4-neon.evidence.json",
           f"epochs/34/gemini-4-neon/audits/0xbfec61c719419422fcf267f556668314db5455aa93737f7269c79b0784530ba0/sellers/{P472}/evidence.json")
# GPT: one clear DIFF (37 of 100) and one SAME in the same audit
GPT_SUMMARY = "submissions/0x5f9ccaeb1cbda3983d4ff1888f724b4bf1a182387ff5d3e67f161612ba378f1c/gpt-6.2-astra.evidence.json"
GPT_AUDIT = "epochs/34/gpt-6.2-astra/audits/0x3667e2acfb664234aa1f0f41062ff0ac35ebba1324ae1f2a468b0b5d1be8fbee/sellers/"
GPT = Case("gpt", GPT_CID, "0x353e35e87116cdb716493ff2c1bdf1fc9b51ea499e323edd7816287de954a944", P4AE, "gpt-6.2-astra",
           GPT_SUMMARY, GPT_AUDIT + P4AE + "/evidence.json")
GPT_SAME = Case("gpt_same", GPT_CID, GPT.tx, P7E9, "gpt-6.2-astra", GPT_SUMMARY, GPT_AUDIT + P7E9 + "/evidence.json")
CASES = {c.key: c for c in (DS, GEM, GPT, GPT_SAME)}

# the DS disputed probes by their position in the disputed list (see tests/fixtures/SOURCES.md for the table)
DS_BISMUTH, DS_PION, DS_OPHIO, DS_ISO, DS_MICA, DS_DOUBAN, DS_JACK = 15, 10, 16, 13, 9, 19, 2


@pytest.fixture(scope="session")
def E():
    return engine_namespace()


def evidence(E, case: Case, epoch: int = 34) -> dict:
    return E.extract(case.summary(), case.seller(), case.peer_sha, case.model, epoch)


def rulings(n: int, unfair=(), reason="BOTH_DEFENSIBLE") -> dict:
    """A model answer: every question FAIR except the 0-based positions in `unfair`."""
    return {"rulings": [{"n": j + 1, "ruling": "UNFAIR" if j in unfair else "FAIR", "reason": reason if j in unfair else "CLEAR"}
                        for j in range(n)]}


# ------------------------------------------------------------------ the VM environment


class Hook:
    """Records transfers the contract emits (withdraw)."""

    def __init__(self):
        self.sent = []

    def __call__(self, vm, req):
        if not isinstance(req, dict):
            return None
        for k in ("EmitExternalMessage", "EthSend"):
            if k in req:
                d = req[k]
                self.sent.append((d["address"].as_hex.lower(), int(d["value"])))
                return {"ok": None}
        return None


class Env:
    pass


@pytest.fixture
def accounts(direct_alice, direct_bob, direct_charlie, direct_owner):
    return {"buyer": direct_owner, "seller": direct_alice, "stranger": direct_bob, "keeper": direct_charlie}


def make_env(direct_vm, direct_deploy, accounts):
    from tests.direct.conftest import to_hex
    direct_vm.warp(iso(DEPLOY))
    direct_vm.sender = accounts["buyer"]
    direct_vm.value = 0
    c = direct_deploy(CONTRACT)
    e = Env()
    e.vm, e.c, e.now, e.acc = direct_vm, c, DEPLOY, accounts
    e.hook = Hook()
    direct_vm._gl_call_hook = e.hook
    e.sent = e.hook.sent
    e.hex = {n: to_hex(a).lower() for n, a in accounts.items()}
    e.paid_in = 0
    return e


@pytest.fixture
def env(direct_vm, direct_deploy, accounts):
    return make_env(direct_vm, direct_deploy, accounts)


def balanced(e):
    t = e.c.totals()
    out = sum(v for _a, v in e.sent)
    assert int(t["withdrawn"]) == out, (t, out)
    assert e.paid_in - out == int(t["held"]) + int(t["credited"]), (t, e.paid_in, out)
    assert sum(int(e.c.credit_of(e.hex[n])) for n in e.acc) == int(t["credited"]), t
    return t


def at(e, minutes: int = 0):
    e.now = e.now + timedelta(minutes=minutes)
    e.vm.warp(iso(e.now))


def call(e, fn, *args, who="keeper", value=0):
    e.vm.warp(iso(e.now))
    e.vm.sender = e.acc[who]
    e.vm.value = value
    try:
        out = getattr(e.c, fn)(*args)
    finally:
        e.vm.value = 0
    e.paid_in += value
    balanced(e)
    return out


def tx_answer(ans, to=None):
    """The eth_getTransactionByHash answer an RPC gives alongside the receipt answer `ans` ((status, body) or None):
    built from the receipt (hash, from, to, block; `to` overrides; a receipt without "to" counts as sent to the audit
    contract). Errors and "no such transaction" pass through unchanged."""
    if ans is None:
        return None
    status, body = ans
    try:
        j = json.loads(body)
        r = j["result"]
    except Exception:
        return ans
    if not isinstance(r, dict):
        return ans
    tx = {"hash": r.get("transactionHash"), "from": r.get("from", "0x" + "00" * 20), "to": to or r.get("to", KBF),
          "blockNumber": r.get("blockNumber"), "input": "0x"}
    return status, json.dumps({"jsonrpc": "2.0", "id": j.get("id", 1), "result": tx}).encode()


def mock_rpc(e, url, method, ans):
    e.vm.mock_web("^" + url.replace(".", r"\.") + "#" + method + "$", {"method": "POST", "status": ans[0], "body": ans[1]})


def serve(e, case: Case = DS, model=None, files=None, receipt=None, receipt_status=200, gateway=PINATA, extra=(), rpcs=None,
          txs=None):
    """Mock the world: every Base RPC answers with the case's receipt (or `rpcs`: one (status, body) per RPC, None for
    no answer) and with the matching transaction (or `txs`, the same way), `gateway` serves the CID's files, the model
    answers `model` (a dict, a raw string, or None)."""
    e.vm.clear_mocks()
    rc = case.receipt if receipt is None else receipt
    answers = rpcs if rpcs is not None else [(receipt_status, rc)] * len(RPCS)
    tx_answers = txs if txs is not None else [tx_answer(a) for a in answers]
    for url, ans, txa in zip(RPCS, answers, tx_answers):
        if ans is not None:
            mock_rpc(e, url, "eth_getTransactionReceipt", ans)
        if txa is not None:
            mock_rpc(e, url, "eth_getTransactionByHash", txa)
    fs = case.files if files is None else files
    for path, body in fs.items():
        if body is None:
            continue
        e.vm.mock_web("^" + gateway.replace(".", r"\.") + case.cid + "/" + path.replace(".", r"\.") + "$",
                      {"status": 200, "body": body})
    for pat, resp in extra:
        e.vm.mock_web(pat, resp)
    if model is not None:
        e.vm.mock_llm(PROMPT_RE, model if isinstance(model, str) else json.dumps(model))


def open_deal(e, case: Case = DS, epoch=34, release=60 * 24, bond=BOND, price=PRICE):
    out = call(e, "open_deal", e.hex["seller"], case.peer_sha, case.model, epoch, release, bond, who="buyer", value=price)
    return out["deal"]


def file_case(e, deal=0, case: Case = DS, who="buyer", mirror="", bond=BOND, tx=None, cid=None):
    return call(e, "file_case", deal, cid or case.cid, tx or case.tx, mirror, who=who, value=bond)["case"]


def verify(e, case_id=0, case: Case = DS, **kw):
    serve(e, case, kw.pop("model", None), **kw)
    return call(e, "verify", case_id)


def hear(e, case_id=0, case: Case = DS, model=None, **kw):
    """Verify first if the case is still FILED (returning the verify result unless the case became VERIFIED), then
    hear it."""
    serve(e, case, model, **kw)
    if e.c.get_case(case_id)["state"] == "FILED":
        r = call(e, "verify", case_id)
        if e.c.get_case(case_id)["state"] != "VERIFIED":
            return r
    return call(e, "hear", case_id)


def leader(e) -> dict:
    return json.loads(json.dumps(e.vm._captured_validators[-1][0]))


def deep(x):
    return copy.deepcopy(x)


def mod():
    for m in list(sys.modules.values()):
        if getattr(m, "WrongModelCourt", None) is not None and hasattr(m, "consensus_hearing"):
            return m
    raise RuntimeError("contract module not found")
