#!/usr/bin/env python3
"""Wrong Model Court command line: check an AntSeed audit before you file, then file and follow a case on GenLayer Studio.

  check   (no account needed) runs the contract's own evidence code (gather_evidence, shared with the contract) on
          the audit: two Base RPCs, the IPFS files by CID, every hash checked. Prints whether the case is eligible,
          the auditor's numbers, the questions that would go to the jury and how many strikes change the outcome.

    python tools/court.py check --cid bafy... --tx 0x... --peer <40-hex peer id> --model deepseek-v4-pro --epoch 34
    python tools/court.py check ... --offline tests/fixtures          # a local copy laid out <cid>/<path>
    python tools/court.py bundle ...                                   # the same, as an Internet Court review input

  Studio (test GEN only; a throwaway account from Studio's faucet, its key in --key-file, default ~/.wmc-studio.json;
  use a second key file to act as the other party):

    python tools/court.py deal    --contract 0x.. --seller 0x.. --peer <hex> --model <name> --epoch 34 --price 5 --bond 1
    python tools/court.py file    --contract 0x.. --deal 0 --cid bafy... --tx 0x... --bond 1
    python tools/court.py verify  --contract 0x.. --case 0
    python tools/court.py hear    --contract 0x.. --case 0
    python tools/court.py expire  --contract 0x.. --case 0
    python tools/court.py release --contract 0x.. --deal 0
    python tools/court.py refund  --contract 0x.. --deal 0
    python tools/court.py withdraw --contract 0x..
    python tools/court.py show    --contract 0x.. --case 0       # the case, and its Internet Court decision

`check` and `bundle` need only the Python standard library. The Studio commands need genlayer-py 0.19.2
(requirements-live.txt).
"""
import argparse
import datetime
import gzip
import json
import os
import sys
import types
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "wrong_model_court.py"
UA = {"User-Agent": "wrong-model-court-cli/2", "Content-Type": "application/json"}


def engine():
    src = CONTRACT.read_text()
    block = src[src.index("# ==== court_engine: begin"):src.index("# ==== court_engine: end ====")]
    ns = {"__name__": "court_engine"}
    exec(compile(block, str(CONTRACT), "exec"), ns)
    return types.SimpleNamespace(**ns)


def online():
    def post(url, body):
        req = urllib.request.Request(url, data=body.encode(), headers=UA, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()

    def get(url):
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    return post, get


def offline(E, root: Path, tx: str):
    """Fetchers over a local copy: every RPC answers with base/receipt-<tx>.json (and, asked for the transaction itself,
    with its hash, sender, recipient and block taken from that receipt), every gateway with <cid>/<path>."""
    def post(url, body):
        raw = (root / "base" / f"receipt-{tx}.json").read_bytes()
        if json.loads(body).get("method") == "eth_getTransactionByHash":
            r = json.loads(raw)["result"]
            return 200, json.dumps({"jsonrpc": "2.0", "id": 1, "result": {k2: r.get(k1) for k1, k2 in (
                ("transactionHash", "hash"), ("from", "from"), ("to", "to"), ("blockNumber", "blockNumber"))}}).encode()
        return 200, raw

    def get(url):
        for g in E.GATEWAYS:
            if url.startswith(g):
                p = root / url[len(g):]
                if p.exists():
                    return 200, p.read_bytes()
                gz = p.parent / (p.name + ".gz")
                if gz.exists():
                    return 200, gzip.decompress(gz.read_bytes())
        return 404, b""
    return post, get


def peer_fingerprint(E, peer: str) -> str:
    """The seller's 40-hex AntSeed peer id -> the SHA-256 the contract stores. Anything else is refused here, before
    it could silently match nothing (NE_NO_SELLER) or be sent on chain."""
    p = str(peer).strip().lower()
    if p.startswith("0x"):
        p = p[2:]
    if not E.valid_peer(p):
        sys.exit(f"--peer must be the seller's AntSeed peer id: exactly 40 hex characters (got {len(p)})")
    return E.peer_hash(p)


def evaluate(a):
    E = engine()
    peer_sha = peer_fingerprint(E, a.peer)
    case = {"cid": a.cid, "tx": a.tx.lower(), "peer_sha256": peer_sha, "model": a.model, "epoch": a.epoch, "mirror": a.mirror}
    post, get = offline(E, Path(a.offline), a.tx.lower()) if a.offline else online()
    g = E.gather_evidence(case, post, get)
    if "result" in g:
        r = g["result"]
        return E, case, {"eligible": False, "decision": r["decision"], "code": r["code"], "detail": r.get("detail", "")}
    ev, anchor = g["ev"], g["anchor"]
    stable = sorted(j for j, d in enumerate(ev["disputed"]) if d["ref_stable"])
    ladder = []
    for k in range(0, E.max_strikes(len(ev["disputed"])) + 1):
        ladder.append((k, E.rerun(ev, stable[:k])["outcome"]))
        if ladder[-1][1] == "OVERTURNED":
            break
    return E, case, {"eligible": True, "anchor": anchor, "facts": ev["facts"], "upheld_by_code": E.shortcut_upheld(ev),
                     "disputed": [{"n": j + 1, "question": d["q"][:160], "reference": d["ref"], "seller": d["seller"],
                                   "grading": d["tol"], "raw_line": d["line"], "reference_stable": d["ref_stable"]}
                                  for j, d in enumerate(ev["disputed"])],
                     "strikes_to_outcome": ladder}


def check(a):
    _E, _case, out = evaluate(a)
    if a.json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return
    if not out["eligible"]:
        print(f"{'NO RULING (try again later)' if out['decision'] == 'NO_RULING' else 'NOT ELIGIBLE'}: {out['code']} {out['detail']}")
        return
    f = out["facts"]
    print(f"Eligible. Audit at Base block {out['anchor']['block']}, epoch {f['epoch']}, seller {f['peer']}, {f['model']}.")
    print(f"Auditor's test: {f['h']} of {f['n']} answers mismatched; baseline p0 {f['p0']}; p {f['p']} (alpha {f['alpha']}): DIFF.")
    if out["anchor"].get("recorded"):
        r, q = out["anchor"]["recorded"].split("/")
        print(f"AntSeed recorded this DIFF with this transaction ({r} of the {q} auditors needed had reported it).")
    if out["upheld_by_code"]:
        print("The DIFF stands even with three quarters of the disputed questions struck: verification upholds it by code.")
    print(f"\n{len(out['disputed'])} questions would go to the jury:")
    for d in out["disputed"]:
        print(f"  [{d['n']:>2}] {d['question'][:90]}\n       reference {d['reference']!r}  seller {d['seller']!r}  ({d['grading']})"
              f"{'' if d['reference_stable'] else '  [reference itself unstable or unreadable]'}")
    print("\nStrikes (questions the reference answered consistently) -> outcome:")
    print("  " + ", ".join(f"{k}: {o}" for k, o in out["strikes_to_outcome"]))


def bundle(a):
    """The case as the Internet Court skill's review input (integrations/genlayer-intelligent-contracts), so an agent
    using that skill can hand it to this court."""
    E, case, out = evaluate(a)
    now = datetime.datetime.now(datetime.timezone.utc).replace(second=0, microsecond=0)
    longest = 60 + 4 * 30 + 60 + 4 * 30  # verify window and hearing window, each with its bounded outage extensions
    review = {
        "mandateId": E.mandate_id(a.model, a.epoch, case["peer_sha256"]),
        "objective": f"The seller serves {a.model} as advertised in AntSeed epoch {a.epoch}.",
        "authoritySummary": "Buyer-held demonstration escrow on GenLayer (Wrong Model Court); trust level Adjudicated.",
        "prohibitedActions": [f"serving a model other than {a.model} under its name"],
        "rubric": ["Was each mismatched answer fairly counted against the seller?",
                   "Does the auditor's own one-sided binomial test still give DIFF without the unfair questions?",
                   "Never decide which model the seller runs."],
        "reviewWindow": {"startsAt": now.strftime("%Y-%m-%dT%H:%MZ"),
                         "endsAt": (now + datetime.timedelta(minutes=longest)).strftime("%Y-%m-%dT%H:%MZ"),
                         "note": "if filed now: 60 minutes to verify the records, then 60 minutes for the jury; each window "
                                 "extends by 30 minutes after a failed fetch, at most four times"},
        "actionReceipts": [{"kind": "AntSeed KBF audit", "baseTx": case["tx"], "ipfsCid": case["cid"],
                            "block": out.get("anchor", {}).get("block"), "evidenceHash": out.get("anchor", {}).get("evidence_hash")}],
        "outputs": [{"artifactId": f"q{d['n']}", "uri": f"ipfs://{case['cid']}", "summary": f"{d['question'][:80]} | reference {d['reference']} | seller {d['seller']}"}
                    for d in out.get("disputed", [])],
        "costs": {"txCount": 4, "nativeGasSpent": "test GEN transaction fees on GenLayer Studio only",
                  "tokenSpent": "the filing bond (at least 10% of the price): returned if the filer wins, the result is a "
                                "split or the case is adjourned by an outage; lost to the other side otherwise",
                  "steps": ["open_deal", "file_case", "verify", "hear"]},
        "priorDecisions": [],
        "eligibility": {k: out[k] for k in ("eligible", "code", "detail") if k in out},
        "decisionMapping": {"UPHELD": "revoke (score 0: buyer refunded)", "OVERTURNED": "continue (score 100: seller paid)",
                            "INCONCLUSIVE": "escalate (score 50: contested; the agreed 50/50 split has already been executed)",
                            "DISMISSED": "continue (score 50: no ruling on the merits; the filer's bond goes to the other side)",
                            "ADJOURNED": "continue (score 50: an outage; bond returned)",
                            "open case": "pending (score 50: an adaptation, not one of the five decisions)"},
        "format": "adapted from the Internet Court skill's GenLayer review input (integrations/genlayer-intelligent-contracts)",
        "court": {"contract": "contracts/wrong_model_court.py", "steps": ["open_deal", "file_case", "verify", "hear", "expire", "withdraw"],
                  "readDecision": "internet_court_summary(case_id)"},
    }
    print(json.dumps(review, indent=1, ensure_ascii=False))


# ------------------------------------------------------------------ Studio


def studio_client(key_file: str):
    from genlayer_py import create_account, create_client
    from genlayer_py.chains import studionet
    keyf = Path(os.path.expanduser(key_file))
    if keyf.exists():
        acct = create_account(json.loads(keyf.read_text())["key"])
    else:
        acct = create_account()
        keyf.write_text(json.dumps({"key": acct.key.hex() if hasattr(acct.key, "hex") else str(acct.key)}))
        os.chmod(keyf, 0o600)
    c = create_client(chain=studionet, account=acct)
    try:
        c.provider.make_request(method="sim_fundAccount", params=[acct.address, 100 * 10**18])
    except Exception:  # noqa: BLE001
        pass
    return c, acct


def studio_send(a, fn, args, value=0):
    sys.path.insert(0, str(ROOT / "tools"))
    import studio as S
    c, acct = studio_client(a.key_file)
    S.ACCTS["cli"] = (c, acct)
    print(f"account {acct.address}", file=sys.stderr)
    tx, r = S.send("cli", a.contract, fn, args, value=value)
    print(json.dumps({"tx": tx, "status": r["status"], "result": r["result"]}, indent=1, default=str))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("check", "bundle"):
        c = sub.add_parser(name)
        c.add_argument("--cid", required=True)
        c.add_argument("--tx", required=True)
        c.add_argument("--peer", required=True, help="the seller's 40-hex AntSeed peer id (hashed before use)")
        c.add_argument("--model", required=True)
        c.add_argument("--epoch", type=int, required=True)
        c.add_argument("--offline")
        c.add_argument("--mirror", default="")
        c.add_argument("--json", action="store_true")

    def studio(name):
        s = sub.add_parser(name)
        s.add_argument("--contract", required=True)
        s.add_argument("--key-file", default="~/.wmc-studio.json")
        return s
    d = studio("deal")
    for k in ("seller", "peer", "model"):
        d.add_argument("--" + k, required=True)
    d.add_argument("--epoch", type=int, required=True)
    d.add_argument("--release-minutes", type=int, default=1440)
    d.add_argument("--price", type=float, required=True, help="test GEN")
    d.add_argument("--bond", type=float, required=True, help="test GEN, at least 10%% of the price")
    f = studio("file")
    for k in ("cid", "tx"):
        f.add_argument("--" + k, required=True)
    f.add_argument("--deal", type=int, required=True)
    f.add_argument("--bond", type=float, required=True)
    f.add_argument("--mirror", default="")
    for name in ("verify", "hear", "expire", "show"):
        studio(name).add_argument("--case", type=int, required=True)
    for name in ("release", "refund"):
        studio(name).add_argument("--deal", type=int, required=True)
    studio("withdraw")
    a = p.parse_args()
    g = 10**18
    if a.cmd == "check":
        check(a)
    elif a.cmd == "bundle":
        bundle(a)
    elif a.cmd == "deal":
        peer_sha = peer_fingerprint(engine(), a.peer)
        studio_send(a, "open_deal", [a.seller, peer_sha, a.model, a.epoch, a.release_minutes, int(a.bond * g)], int(a.price * g))
    elif a.cmd == "file":
        studio_send(a, "file_case", [a.deal, a.cid, a.tx, a.mirror], int(a.bond * g))
    elif a.cmd in ("verify", "hear", "expire"):
        studio_send(a, a.cmd, [a.case])
    elif a.cmd in ("release", "refund"):
        studio_send(a, a.cmd, [a.deal])
    elif a.cmd == "withdraw":
        studio_send(a, "withdraw", [])
    elif a.cmd == "show":
        c, _ = studio_client(a.key_file)
        out = {"case": c.read_contract(address=a.contract, function_name="get_case", args=[a.case]),
               "internet_court": c.read_contract(address=a.contract, function_name="internet_court_summary", args=[a.case])}
        print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
