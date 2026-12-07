#!/usr/bin/env python3
"""Wrong Model Court on GenLayer Studio (studionet): real AntSeed audits, real validators, test GEN.

Throwaway accounts funded from Studio's faucet; keys in LIVE_KEY_DIR (default ~/.wmc-keys), never printed, never
committed. Every transaction is written to examples/live-<tag>.json as it happens (redacted: no peer ids).

    python tools/live.py <tag> [ds,gem,gpt,attack,fake3,m1]    (in a venv from requirements-live.txt)

Resumable: run the same command again after an interruption. The record keeps the contract, the accounts and every
transaction sent (written as SENT before waiting for it); a rerun first waits for any transaction still open, then reads
each deal and case from the contract and only sends what the chain shows is still missing.

Cases (tools/cases.local.json, see tools/cases.example.json; tests/fixtures/SOURCES.md):
  ds      the borderline DIFF (24 of 120 mismatched, p 0.0187): the validators' own models rule on 24 questions
  gem     a DIFF raised by the tokenizer pre-check: NOT_ELIGIBLE. Its deal releases after 60 minutes, so the run ends
          with the escrow released and withdrawn (no test GEN left held)
  gpt     a clear DIFF (37 of 100), filed by the seller: UPHELD by code at verification, no model needed
  attack  the first audit's C1 attack: the seller files a case citing a Base transaction that does not exist, to block
          the buyer's refund; it must be dismissed (bond to the buyer), after which the buyer files the clear audit
  fake3   the second audit's N1 attack: the seller files three such cases to use up the case limit. Each is
          dismissed; a seller refiling at once is refused (the next hour is the buyer's); a fourth seller filing is
          refused; the buyer still files the clear audit and is refunded
  m1      the third audit's M1 attack: the buyer files a case citing a real Base transaction with a large record that
          is not an AntSeed audit. It must be dismissed from the transaction's own short record (deposit to the
          seller), not set aside; the buyer then files the clear audit and is refunded
"""
import hashlib
import json
import sys
import threading
import time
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
BOGUS_TX = "0x" + "ab" * 32
# a real Base mainnet transaction (block 67,385,000) with a large record: 266 events, about 178 KB of receipt JSON. It
# was not sent to AntSeed's audit contract. Found by scanning Base blocks for the receipts with the most events.
M1_TX = "0x7b914dd853cc2e5841722ac167ff4f0327737ef4b6401f8965077368af3d6631"
DONE_STATES = ("ACCEPTED", "FINALIZED")
PLANS = {  # (filer, what it cites), in filing order
    "ds": [("buyer", "real")], "gem": [("buyer", "real")], "gpt": [("seller", "real")],
    "attack": [("seller", "bogus"), ("buyer", "real")],
    "fake3": [("seller", "bogus"), ("seller", "bogus"), ("seller", "bogus"), ("buyer", "real")],
    "m1": [("buyer", "m1"), ("buyer", "real")],
}
SOURCE = {"ds": "ds", "gem": "gem", "gpt": "gpt", "attack": "gpt", "fake3": "gpt", "m1": "gpt"}
RELEASE = {"gem": 60}  # minutes; every other deal 24 h
MAX_VERIFY, MAX_HEAR = 6, 4


class Record:
    def __init__(self, path: Path, head: dict):
        self.path = path
        if path.exists():
            self.data = json.loads(path.read_text())
            self.data.setdefault("resumed", []).append(utc())
        else:
            self.data = dict(head, rows=[], started=utc(), flags={})
        self.flush()

    def add(self, row):
        with LOCK:
            self.data["rows"].append(row)
            self.flush()
            return len(self.data["rows"]) - 1

    def update(self, i, row):
        with LOCK:
            self.data["rows"][i] = row
            self.flush()

    def flag(self, name, value=None):
        with LOCK:
            if value is not None:
                self.data.setdefault("flags", {})[name] = value
                self.flush()
            return self.data.setdefault("flags", {}).get(name)

    def flush(self):  # records are redacted as written: no seller peer ids in the repository
        self.path.write_text(redact_text(json.dumps(self.data, indent=1, default=str)))


def finish_row(rec, i, row, r):
    status = r.get("status")
    if status in DONE_STATES and r.get("execution") != "SUCCESS":
        status = "CONTRACT_ERROR"
    row = dict(row, status=status, execution=r.get("execution"), result=r.get("result"), votes=r.get("votes"), at=utc())
    rec.update(i, row)
    log(f"[{row['case']}] {row['step']:10} {status} {json.dumps(row['result'], default=str)[:300]}")
    return row


def send(rec, key, role, addr, fn, args, value=0, case_id=None):
    """One send only (a retry after the node took it would be a second transaction): the row is written as SENT with
    its hash before waiting, so an interrupted run can find it again (resume_open_rows)."""
    c, a = S.ACCTS[role]
    row = {"case": key, "case_id": case_id, "step": fn, "role": role, "contract": addr, "tx": None, "status": "SENDING",
           "value": str(value), "args": list(args), "at": utc()}
    try:
        fees = S._backoff(lambda: S._fees(c, a, addr, fn, args, value), "fee estimate")
        tx = S._backoff(lambda: c.write_contract(address=addr, function_name=fn, args=args, value=value, fees=fees), fn)
    except Exception as e:  # noqa: BLE001
        row.update(status="SEND_FAILED", result=str(e)[:300])
        rec.add(row)
        log(f"[{key}] {fn:10} SEND_FAILED {str(e)[:200]}")
        return row
    row.update(tx=tx, status="SENT")
    i = rec.add(row)
    try:
        r = S.result(S.wait(c, tx))
    except Exception as e:  # noqa: BLE001
        log(f"[{key}] {fn:10} no receipt yet for {tx}: {str(e)[:120]} (the row stays SENT; a rerun resolves it)")
        return row
    return finish_row(rec, i, row, r)


def resume_open_rows(rec):
    for i, row in enumerate(list(rec.data["rows"])):
        if row.get("status") == "SENT" and row.get("tx"):
            log(f"resuming: waiting for {row['step']} {row['tx']}")
            c, _a = next(iter(S.ACCTS.values()))
            finish_row(rec, i, row, S.result(S.wait(c, row["tx"], seconds=1800)))


def done(row) -> dict:
    return row["result"] if row.get("status") in DONE_STATES and isinstance(row.get("result"), dict) else {}


def attempts(rec, case_id, step) -> int:
    return sum(1 for r in rec.data["rows"] if r.get("case_id") == case_id and r.get("step") == step and r.get("tx"))


def sleep_until_minute(m, extra=75):
    while time.time() < m * 60 + extra:
        time.sleep(30)


def drive(rec, key, role, addr, case_id):
    """verify (retrying a failed fetch), then hear (up to MAX_HEAR times), then, if no ruling, expire after the window.
    Every decision is taken from the case as the contract has it now."""
    while True:
        c = S.view(addr, "get_case", [case_id])
        if c["state"] not in ("FILED", "VERIFIED"):
            return c
        if time.time() >= int(c["deadline"]) * 60 + 60:
            send(rec, key, role, addr, "expire", [case_id], case_id=case_id)
            continue
        step, cap = ("verify", MAX_VERIFY) if c["state"] == "FILED" else ("hear", MAX_HEAR)
        if attempts(rec, case_id, step) >= cap:
            log(f"[{key}] case {case_id}: {cap} {step} attempts without a result; waiting for the window to close, then expire")
            sleep_until_minute(int(c["deadline"]))
            continue
        r = done(send(rec, key, role, addr, step, [case_id], case_id=case_id))
        if r.get("decision") == "NO_RULING":
            time.sleep(60)


def cite(key, kind):
    c = CASES[SOURCE[key]]
    return c["cid"], {"real": c["tx"], "bogus": BOGUS_TX, "m1": M1_TX}[kind]


def find_deal(addr, buyer):
    n = int(S.view(addr, "totals", [])["deals"])
    for i in range(n):
        if S.view(addr, "get_deal", [i])["buyer"] == buyer.lower():
            return i
    return None


def run_case(rec, key, addr):
    try:
        _run_case(rec, key, addr)
    except Exception as e:  # noqa: BLE001
        log(f"[{key}] stopped: {e!r} (rerun the same command to resume)")
        raise


def _run_case(rec, key, addr):
    src = CASES[SOURCE[key]]
    b, s = f"{key}-buyer", f"{key}-seller"
    buyer, seller = S.ACCTS[b][1].address, S.ACCTS[s][1].address
    deal = find_deal(addr, buyer)
    if deal is None:
        peer_sha = hashlib.sha256(src["peer"].lower().encode()).hexdigest()
        row = send(rec, key, b, addr, "open_deal", [seller, peer_sha, src["model"], 34, RELEASE.get(key, 24 * 60), BOND], value=PRICE)
        if "deal" not in done(row):
            return
        deal = row["result"]["deal"]
    plan = PLANS[key]
    while True:
        d = S.view(addr, "get_deal", [deal])
        ids = d["cases"]
        if ids:
            last = S.view(addr, "get_case", [ids[-1]])
            if last["state"] in ("FILED", "VERIFIED"):
                drive(rec, key, b, addr, ids[-1])
                continue
        n = len(ids)
        if key == "fake3" and n == 1 and not rec.flag("fake3_refile_refused"):
            # the seller tries to refile at once, into the buyer's hour: refused (skipped if a restart let the hour pass)
            if time.time() > int(d.get("buyer_turn_until", 0)) * 60 - 120:
                rec.flag("fake3_refile_refused", "skipped: the buyer's hour had passed when the run resumed")
                continue
            cid, tx = cite(key, "bogus")
            row = send(rec, key, s, addr, "file_case", [deal, cid, tx, MIRROR], value=BOND)
            rec.flag("fake3_refile_refused", row.get("tx") or "send failed")
            continue
        if key == "fake3" and n == 3 and not rec.flag("fake3_fourth_refused"):
            cid, tx = cite(key, "bogus")
            row = send(rec, key, s, addr, "file_case", [deal, cid, tx, MIRROR], value=BOND)
            rec.flag("fake3_fourth_refused", row.get("tx") or "send failed")
            continue
        if n >= len(plan) or d["state"] != "OPEN":
            break
        filer, kind = plan[n]
        if filer == "seller" and time.time() < int(d.get("buyer_turn_until", 0)) * 60:
            log(f"[{key}] the next hour is the buyer's; the seller waits until minute {d['buyer_turn_until']}")
            sleep_until_minute(int(d["buyer_turn_until"]))
            continue
        cid, tx = cite(key, kind)
        row = send(rec, key, b if filer == "buyer" else s, addr, "file_case", [deal, cid, tx, MIRROR], value=BOND)
        if "case" not in done(row):
            log(f"[{key}] filing failed; stopping this case")
            return
    if key == "gem":  # the dismissed case reopened the deal: release it after its time, so nothing stays held
        d = S.view(addr, "get_deal", [deal])
        if d["state"] == "OPEN":
            sleep_until_minute(int(d["release_at"]))
            send(rec, key, b, addr, "release", [deal])
    names, counts = {}, {}
    for i, (filer, kind) in zip(S.view(addr, "get_deal", [deal])["cases"], plan):
        counts[kind] = counts.get(kind, 0) + 1
        names[i] = kind + (str(counts[kind]) if kind == "bogus" else "")
    ids = S.view(addr, "get_deal", [deal])["cases"]
    with LOCK:
        rec.data.setdefault("cases", {})[key] = {
            "deal": deal, "cases": {names.get(i, str(i)): S.view(addr, "get_case", [i]) for i in ids},
            "final": S.view(addr, "get_case", [ids[-1]]) if ids else {},
            "internet_court": S.view(addr, "internet_court_summary", [ids[-1]]) if ids else {},
            "deal_after": S.view(addr, "get_deal", [deal])}
    rec.flush()
    for role in (b, s):
        if int(S.view(addr, "credit_of", [S.ACCTS[role][1].address])) > 0:
            send(rec, key, role, addr, "withdraw", [])


def main():
    tag = sys.argv[1]
    keys = sys.argv[2].split(",") if len(sys.argv) > 2 else list(PLANS)
    path = ROOT / "examples" / f"live-{tag}.json"
    code_sha = hashlib.sha256(CODE.read_bytes()).hexdigest()
    rec = Record(path, {"kind": "live", "tag": tag, "network": "studionet", "code_sha256": code_sha})
    if rec.data["code_sha256"] != code_sha:
        sys.exit("the contract file changed since this record was started: use a new tag")
    roles = ["deployer"] + [f"{k}-{r}" for k in keys for r in ("buyer", "seller")]
    stem = f"live-{tag}"
    if rec.data.get("accounts"):
        for r in rec.data["accounts"]:
            S.load_account(stem, r)
        missing = [r for r in roles if r not in rec.data["accounts"]]
        if missing:
            S.make_accounts(stem, missing, fund=100)
    else:
        S.make_accounts(stem, roles, fund=100)
    rec.data["accounts"] = {r: S.ACCTS[r][1].address for r in S.ACCTS}
    rec.flush()
    resume_open_rows(rec)
    if not rec.data.get("contract"):
        tx, addr, res = S.deploy("deployer", CODE.read_text(), [])
        rec.data["contract"], rec.data["deploy_tx"] = addr, tx
        rec.add({"case": "-", "step": "deploy", "contract": addr, "tx": tx, "status": res.get("status"), "execution": res.get("execution")})
        log(f"deployed {addr} ({res.get('status')} {res.get('execution')})")
        if res.get("execution") != "SUCCESS":
            return
    addr = rec.data["contract"]
    with ThreadPoolExecutor(max_workers=len(keys)) as ex:
        list(ex.map(lambda k: run_case(rec, k, addr), keys))
    rec.data["totals"] = S.view(addr, "totals", [])
    rec.data["finished"] = utc()
    rec.flush()
    log("done")


if __name__ == "__main__":
    main()
