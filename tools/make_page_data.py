#!/usr/bin/env python3
"""Build docs/data.js (window.WMC) for the web page from the real fixtures and the live records.

    python3 tools/make_page_data.py [examples/live-<tag>.json ...]

Sellers appear by shortened peer id only.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.direct.common import DS, GEM, GPT, GPT_SAME, engine_namespace  # noqa: E402

EXPLORER = "https://explorer-studio.genlayer.com"


def case_data(E, c):
    ev = E.extract(c.summary(), c.seller(), c.peer_sha, c.model, 34)
    rc = E.parse_receipt(c.receipt, c.tx, c.cid)
    out = {"key": c.key, "cid": c.cid, "base_tx": c.tx, "block": rc["block"], "evidence_hash": rc["evidence_hash"],
           "auditor": rc["auditor"][:10], "model": c.model, "seller": c.peer[:8], "epoch": rc["epoch"], "code": ev["code"],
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
            if r.get("step") not in ("verify", "hear") or not settles:
                continue  # the page shows recorded rulings; every attempt is in examples/ and PROGRESS.md
            out.append({"run": d.get("tag"), "contract": r.get("contract"), "case": r.get("case"), "step": r.get("step"), "tx": r.get("tx"),
                        "status": r.get("status"), "decision": res.get("decision"), "code": res.get("code"),
                        "outcome": res.get("outcome"), "by_code": res.get("by_code", False),
                        "rerun": res.get("rerun"), "at": r.get("at"), "code_sha256": d.get("code_sha256")})
        for key, v in (d.get("cases") or {}).items():
            fin = v.get("final") or {}
            out.append({"run": d.get("tag"), "contract": d.get("contract"), "case": key, "step": "final", "outcome": fin.get("outcome"),
                        "state": fin.get("state"), "struck_ids": (fin.get("ruling") or {}).get("struck_ids"),
                        "reasons": (fin.get("ruling") or {}).get("reasons"), "by_code": (fin.get("ruling") or {}).get("by_code"),
                        "rerun": (fin.get("ruling") or {}).get("rerun"), "hearings": fin.get("hearings")})
    return out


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
    data = {"generated": "6 Dec 2026", "explorer": EXPLORER,
            "contract": {"address": final.get("contract"), "deploy_tx": final.get("deploy_tx"), "code_sha256": final.get("code_sha256")}, "cases": {c.key: case_data(E, c) for c in (DS, GEM, GPT, GPT_SAME)},
            "live": live_rows([a for a in sys.argv[1:] if "/live-" in a]),
            "jury": jury(E, [a for a in sys.argv[1:] if "/jury-" in a]),
            "antscan": {"as_of": "6 Dec 2026", "audits": 192, "diff_services": 86, "hash_verified": "191 / 192"}}
    (ROOT / "docs" / "data.js").write_text("window.WMC = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("docs/data.js", len((ROOT / "docs" / "data.js").read_text()))


if __name__ == "__main__":
    main()
