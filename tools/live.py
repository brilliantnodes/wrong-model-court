#!/usr/bin/env python3
"""Wrong Model Court on GenLayer Studio (studionet): real AntSeed audits, real validators, test GEN.

Throwaway accounts funded from Studio's faucet; keys in LIVE_KEY_DIR (default ~/.wmc-keys), never printed, never
committed. Every transaction is written to examples/live-<tag>.json as it happens (redacted: no peer ids).

    python tools/live.py <tag> [ds,gem,gpt,attack,fake3]    (in a venv from requirements-live.txt)

Cases (tools/cases.local.json, see tools/cases.example.json; tests/fixtures/SOURCES.md):
  ds   the borderline DIFF (24 of 120 mismatched, p 0.0187): the validators' own models rule on 24 questions
  gem  a DIFF raised by the tokenizer pre-check: NOT_ELIGIBLE
  gpt  a clear DIFF (37 of 100): UPHELD by code at verification, no model needed
  attack  the first audit's C1 attack: the seller files a case citing a Base transaction that does not exist, to block
          the buyer's refund; it must be dismissed (bond to the buyer), after which the buyer files the clear audit
  fake3   the second audit's N1 attack: the seller files three such cases to use up the case limit; each is dismissed,
          a fourth seller filing is refused, and the buyer still files the clear audit and is refunded
"""
import hashlib
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import G, log, utc  # noqa: E402
from redact import redact_text  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "contracts" / "wrong_model_court.py"
LOCK = threading.Lock()
# The real seller peer ids are not committed (privacy): copy tools/cases.example.json to tools/cases.local.json (ignored by
# git) and fill in each seller's peer id from the audit's publication.json or antscan.co.
CASES = json.loads((ROOT / "tools" / ("cases.local.json" if (ROOT / "tools" / "cases.local.json").exists() else "cases.example.json")).read_text())
PRICE, BOND = 5 * G, 1 * G
MIRROR = ""  # optional: any other IPFS gateway prefix; the contract already tries four gateways


class Record:
    def __init__(self, path: Path, head: dict):
        self.path, self.data = path, dict(head, rows=[], started=utc())
        self.flush()

    def add(self, row):
        with LOCK:
            self.data["rows"].append(row)
            self.flush()

    def flush(self):  # records are redacted as written: no seller peer ids in the repository
        self.path.write_text(redact_text(json.dumps(self.data, indent=1, default=str)))


def send(rec, key, role, addr, fn, args, value=0):
    try:
        tx, r = S.send(role, addr, fn, args, value=value)
    except Exception as e:  # noqa: BLE001
        tx, r = None, {"status": "SEND_FAILED", "result": str(e)[:300], "votes": {}, "execution": None}
    status = r.get("status")
    if status in ("ACCEPTED", "FINALIZED") and r.get("execution") != "SUCCESS":
        status = "CONTRACT_ERROR"
    row = {"case": key, "step": fn, "role": role, "contract": addr, "tx": tx, "status": status, "execution": r.get("execution"),
           "value": str(value), "result": r.get("result"), "votes": r.get("votes"), "at": utc()}
    rec.add(row)
    res = r.get("result")
    log(f"[{key}] {fn:10} {status} {json.dumps(res, default=str)[:300]}")
    return row


BOGUS_TX = "0x" + "ab" * 32


def done(row) -> dict:
    return row["result"] if row["status"] in ("ACCEPTED", "FINALIZED") and isinstance(row["result"], dict) else {}


def drive(rec, key, role, addr, case):
    """verify (retrying a failed fetch), then hear (up to three times), then, if no ruling, expire after the window."""
    for attempt in range(1, 4):
        r = done(send(rec, key, role, addr, "verify", [case]))
        if r.get("decision") in ("VERIFIED", "NOT_ELIGIBLE"):
            break
    st = S.view(addr, "get_case", [case])
    if st.get("state") == "VERIFIED":
        for attempt in range(1, 4):
            r = done(send(rec, key, role, addr, "hear", [case]))
            if r.get("decision") == "RULED":
                break
    st = S.view(addr, "get_case", [case])
    if st.get("state") in ("FILED", "VERIFIED"):  # no ruling (the jury did not agree): wait out the window, then expire
        import time
        log(f"[{key}] no ruling recorded; waiting for the window to close, then expire")
        while int(S.view(addr, "get_case", [case])["deadline"]) * 60 > time.time():
            time.sleep(60)
        time.sleep(90)
        send(rec, key, role, addr, "expire", [case])
    return S.view(addr, "get_case", [case])


def run_case(rec, key, addr):
    c = CASES["gpt" if key in ("attack", "fake3") else key]
    b, s = f"{key}-buyer", f"{key}-seller"
    seller_addr = S.ACCTS[s][1].address
    peer_sha = hashlib.sha256(c["peer"].lower().encode()).hexdigest()
    row = send(rec, key, b, addr, "open_deal", [seller_addr, peer_sha, c["model"], 34, 24 * 60, BOND], value=PRICE)
    if "deal" not in done(row):
        return
    deal = row["result"]["deal"]
    cases = []
    if key in ("attack", "fake3"):
        for n in range(1 if key == "attack" else 3):
            row = send(rec, key, s, addr, "file_case", [deal, c["cid"], BOGUS_TX, MIRROR], value=BOND)
            if "case" not in done(row):
                return
            cases.append((f"bogus{n + 1}", row["result"]["case"], b))
            drive(rec, key, b, addr, row["result"]["case"])
        if key == "fake3":  # a fourth seller filing must be refused: the seller's three filings are used up
            send(rec, key, s, addr, "file_case", [deal, c["cid"], BOGUS_TX, MIRROR], value=BOND)
        filer = b
    else:
        filer = b if c["filer"] == "buyer" else s
    row = send(rec, key, filer, addr, "file_case", [deal, c["cid"], c["tx"], MIRROR], value=BOND)
    if "case" in done(row):
        cases.append(("real", row["result"]["case"], b))
        drive(rec, key, b, addr, row["result"]["case"])
    rec.data.setdefault("cases", {})[key] = {"deal": deal, "cases": {name: S.view(addr, "get_case", [i]) for name, i, _ in cases},
                                              "final": S.view(addr, "get_case", [cases[-1][1]]) if cases else {},
                                              "internet_court": S.view(addr, "internet_court_summary", [cases[-1][1]]) if cases else {},
                                              "deal_after": S.view(addr, "get_deal", [deal])}
    rec.flush()
    for role in (b, s):
        if int(S.view(addr, "credit_of", [S.ACCTS[role][1].address])) > 0:
            send(rec, key, role, addr, "withdraw", [])


def main():
    tag = sys.argv[1]
    keys = sys.argv[2].split(",") if len(sys.argv) > 2 else ["ds", "gem", "gpt", "attack", "fake3"]
    rec = Record(ROOT / "examples" / f"live-{tag}.json", {"kind": "live", "tag": tag, "network": "studionet",
                                                          "code_sha256": hashlib.sha256(CODE.read_bytes()).hexdigest()})
    roles = ["deployer"] + [f"{k}-{r}" for k in keys for r in ("buyer", "seller")]
    S.make_accounts(f"live-{tag}", roles, fund=100)
    rec.data["accounts"] = {r: S.ACCTS[r][1].address for r in roles}
    tx, addr, res = S.deploy("deployer", CODE.read_text(), [])
    rec.data["contract"], rec.data["deploy_tx"] = addr, tx
    rec.add({"case": "-", "step": "deploy", "contract": addr, "tx": tx, "status": res.get("status"), "execution": res.get("execution")})
    log(f"deployed {addr} ({res.get('status')} {res.get('execution')})")
    if res.get("execution") != "SUCCESS":
        return
    with ThreadPoolExecutor(max_workers=len(keys)) as ex:
        list(ex.map(lambda k: run_case(rec, k, addr), keys))
    rec.data["totals"] = S.view(addr, "totals", [])
    rec.data["finished"] = utc()
    rec.flush()
    log("done")


if __name__ == "__main__":
    main()
