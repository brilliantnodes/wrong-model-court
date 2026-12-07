#!/usr/bin/env python3
"""Build docs/data.js (window.WMC) for the web page from the real fixtures and the live records.

    python3 tools/make_page_data.py [examples/live-<tag>.json ...]

Sellers appear under fictional labels (Seller A, B, C); their 8-character AntSeed short ids appear only in the page's
fine print.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.direct.common import DS, GEM, GPT, GPT_SAME, engine_namespace  # noqa: E402

MANIFEST = json.loads((ROOT / "tests" / "fixtures" / "MANIFEST.json").read_text())


def original_evidence_hash(tx: str) -> str:
    """The evidence hash Base really records for this audit (the test copies are re-anchored, so theirs differs)."""
    for f in MANIFEST["files"]:
        if f.get("base_tx") == tx:
            return f["original_evidence_hash"]
    return ""

EXPLORER = "https://explorer-studio.genlayer.com"
LABELS = {"472f6914": "Seller A", "4ae1f7ab": "Seller B", "7e990549": "Seller C"}


def case_data(E, c):
    ev = E.extract(c.summary(), c.seller(), c.peer_sha, c.model, 34)
    rc = E.parse_receipt(c.receipt, c.tx, c.cid)
    out = {"key": c.key, "cid": c.cid, "base_tx": c.tx, "block": rc["block"], "evidence_hash": original_evidence_hash(c.tx),
           "test_copy_evidence_hash": rc["evidence_hash"],
           "auditor": rc["auditor"][:10], "model": c.model, "seller": c.peer[:8], "label": LABELS.get(c.peer[:8], "a seller"), "epoch": rc["epoch"], "code": ev["code"],
           "detail": ev.get("detail", "")}
    st = c.seller()["result"]["stats"]
    out["auditor_stats"] = {"h": st["targetHamming"], "n": st["targetTotal"], "self_h": st["selfHamming"], "self_n": st["selfTotal"],
                            "p0": st["p0Cp99"], "p": st["pValueBinomial"]}
    if not ev["code"]:
        out["facts"] = ev["facts"]
        out["shortcut"] = E.shortcut_upheld(ev)
        out["max_strikes"] = E.max_strikes(len(ev["disputed"]))
        out["band"] = E.strike_band(len(ev["disputed"]))
        out["calib_bad"] = ev["calib_bad"]
        out["calib_ok"] = ev["calib_ok"]
        out["disputed"] = [{"i": d["i"], "id": d["id"], "q": d["q"], "ref": d["ref"], "seller": d["seller"], "tol": d["tol"],
                            "line": d["line"], "stable": d["ref_stable"]} for d in ev["disputed"]]
        mv = c.seller()["result"]["matchVector"]
        out["match_vector"] = [(-1 if x is None else x) for x in mv]
    return out


def live_rows(paths):
    """paths: examples/live-<tag>.json, optionally with :case,case to keep only those cases."""
    out = []
    for spec in paths:
        p, _, only = spec.partition(":")
        keep = set(only.split(",")) if only else None
        d = json.loads(Path(p).read_text())
        d["rows"] = [r for r in d.get("rows", []) if keep is None or r.get("case") in keep]
        d["cases"] = {k: v for k, v in (d.get("cases") or {}).items() if keep is None or k in keep}
        for r in d.get("rows", []):
            res = r.get("result") if isinstance(r.get("result"), dict) else {}
            settles = res.get("decision") in ("RULED", "NOT_ELIGIBLE") or res.get("outcome")
            if r.get("status") not in ("ACCEPTED", "FINALIZED"):
                continue  # an UNDETERMINED transaction carries the leader's proposal, which changed nothing
            if r.get("step") not in ("verify", "hear", "expire") or not settles:
                continue  # the page shows recorded rulings; every attempt is in examples/ and PROGRESS.md
            out.append({"run": d.get("tag"), "contract": r.get("contract"), "case": r.get("case"), "step": r.get("step"), "tx": r.get("tx"),
                        "status": r.get("status"), "decision": res.get("decision"), "code": res.get("code"),
                        "outcome": res.get("outcome"), "by_code": res.get("by_code", False),
                        "rerun": res.get("rerun"), "at": r.get("at"), "code_sha256": d.get("code_sha256")})
        for key, v in (d.get("cases") or {}).items():
            fin = v.get("final") or {}
            out.append({"run": d.get("tag"), "contract": d.get("contract"), "case": key, "step": "final", "outcome": fin.get("outcome"),
                        "case_id": fin.get("id"), "internet_court": v.get("internet_court"),
                        "state": fin.get("state"), "struck_ids": (fin.get("ruling") or {}).get("struck_ids"),
                        "reasons": (fin.get("ruling") or {}).get("reasons"), "by_code": (fin.get("ruling") or {}).get("by_code"),
                        "rerun": (fin.get("ruling") or {}).get("rerun"), "hearings": fin.get("hearings")})
    order = {"ds": 0, "gpt": 1, "gem": 2, "attack": 3, "fake3": 4, "m1": 5}
    return sorted(out, key=lambda r: (order.get(r.get("case"), 9), r.get("step") == "final", r.get("at") or ""))


STARRED = {0, 3, 5, 7, 9, 10, 11, 13, 15, 16, 22}  # our own reading: the 11 contested questions (tests/fixtures/SOURCES.md)
JACK = 2  # the Jack Ryan question: we consider the reference answer correct


def live_note(E, paths) -> str:
    """One plain sentence on how the borderline ruling came about (attempts, and what the deciding reading struck)."""
    ev = E.extract(DS.summary(), DS.seller(), DS.peer_sha, DS.model, 34)
    pos = {d["id"]: j for j, d in enumerate(ev["disputed"])}
    for spec in paths:
        d = json.loads(Path(spec.partition(":")[0]).read_text())
        rows = [r for r in d.get("rows", []) if r.get("case") == "ds" and r.get("step") == "hear"]
        fin = ((d.get("cases") or {}).get("ds") or {}).get("final") or {}
        ids = (fin.get("ruling") or {}).get("struck_ids")
        if not rows or ids is None:
            continue
        struck = sorted(pos[i] for i in ids)
        ours = [j for j in struck if j in STARRED]
        kept = [j for j in struck if j not in STARRED]
        undetermined = sum(1 for r in rows if r.get("status") == "UNDETERMINED")
        out = []
        if undetermined:
            ordinal = {2: "second", 3: "third", 4: "fourth"}.get(len(rows), f"number {len(rows)}")
            first = {1: "the first", 2: "the first two", 3: "the first three"}.get(undetermined, f"{undetermined} earlier ones")
            out.append(f"The borderline ruling came on the {ordinal} hearing: {first} ended with no agreement among the "
                       f"validators, which changes nothing.")
        same = E.rerun(ev, ours)["outcome"] == fin.get("outcome")
        if fin.get("outcome") == "INCONCLUSIVE" and len(struck) == 1:
            out.append("The lead validator's reading struck only one of the " + str(len(ev["disputed"])) + " questions"
                       + (" (the bismuth question, one of the 11 we think are contested)" if struck == [pos.get("llm:physics:8abb7704f451")] else "")
                       + ". That leaves the verdict one question from the line, so the money split. Striking three of the contested "
                       "questions would have overturned it (try \"Strike the clearest three\" above).")
            return " ".join(out)
        out.append(f"The deciding reading struck {len(struck)} of {len(ev['disputed'])} questions: {len(ours)} of the 11 we think are "
                   f"contested, and {len(kept)} we would keep" + (" (including the Jack Ryan question, whose expected answer is right)" if JACK in kept else "")
                   + (f". On our {len(ours)} alone the outcome is the same." if same else f". On our {len(ours)} alone the outcome would differ."))
        return " ".join(out)
    return ""


def jury(E, paths):
    import ast
    ev = E.extract(DS.summary(), DS.seller(), DS.peer_sha, DS.model, 34)
    out = []
    for p in paths:
        d = json.loads(Path(p).read_text())
        for r in d.get("runs", []):
            raw = r.get("raw", "")
            if raw.startswith("{'"):
                try:
                    raw = json.dumps(ast.literal_eval(raw))
                except Exception:  # noqa: BLE001
                    pass
            rd = E.read_rulings(raw, len(ev["disputed"]))
            out.append({"model": (r.get("model") or "").replace("policy:prd-", "").split("/")[-1], "tx": r.get("tx"),
                        "code": rd["code"], "struck": rd["struck"],
                        "outcome": E.rerun(ev, rd["struck"])["outcome"] if rd["code"] == "" else None})
    return out


def main():
    E = engine_namespace()
    final = json.loads(Path([a for a in sys.argv[1:] if "/live-" in a][0].split(":")[0]).read_text())
    data = {"generated": "8 Dec 2026", "explorer": EXPLORER, "rpc": "https://studio.genlayer.com/api",
            "contract": {"address": final.get("contract"), "deploy_tx": final.get("deploy_tx"), "code_sha256": final.get("code_sha256")}, "cases": {c.key: case_data(E, c) for c in (DS, GEM, GPT, GPT_SAME)},
            "live": live_rows([a for a in sys.argv[1:] if "/live-" in a]),
            "jury": jury(E, [a for a in sys.argv[1:] if "/jury-" in a]),
            "live_note": live_note(E, [a for a in sys.argv[1:] if "/live-" in a]),
            "antscan": {"as_of": "6 Dec 2026", "audits": 192, "diff_services": 86, "hash_verified": "191 / 192"}}
    (ROOT / "docs" / "data.js").write_text("window.WMC = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("docs/data.js", len((ROOT / "docs" / "data.js").read_text()))


if __name__ == "__main__":
    main()
