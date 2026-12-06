#!/usr/bin/env python3
"""How do Studio validators' models read the 24 disputed questions of the real borderline case? Sends the court's exact
prompt to contracts/tools/jury_probe.py N times; each transaction's leader answers with its own model. Records the
leader's model, its strikes (parsed by the court's own code) and the rerun outcome in examples/jury-<tag>.json.

    python tools/jury_probe.py <tag> [N]          (in a venv from requirements-live.txt)
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.direct.common import DS, engine_namespace  # noqa: E402


def leader_model(tx):
    c, _a = next(iter(S.ACCTS.values()))
    t = S._tx(c, tx)
    lr = (t.get("consensus_data") or {}).get("leader_receipt") or []
    lr = lr[0] if isinstance(lr, list) and lr else (lr or {})
    return ((lr.get("node_config") or {}).get("primary_model") or {}).get("model", "")


def main():
    tag = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    E = engine_namespace()
    ev = E.extract(DS.summary(), DS.seller(), DS.peer_sha, DS.model, 34)
    prompt = E.court_prompt(ev["facts"], ev["disputed"])
    roles = [f"j{i}" for i in range(n)]
    S.make_accounts(f"jury-{tag}", roles, fund=30)
    code = (ROOT / "contracts" / "tools" / "jury_probe.py").read_text()
    out = {"tag": tag, "started": utc(), "case": "ds", "prompt_chars": len(prompt), "runs": []}

    def one(role):
        try:
            _tx, addr, _ = S.deploy(role, code, [])
            tx, r = S.send(role, addr, "read", [prompt])
        except Exception as e:  # noqa: BLE001
            return {"role": role, "status": "SEND_FAILED", "error": str(e)[:200]}
        raw = r.get("result") if isinstance(r.get("result"), str) else ""
        if raw.startswith("{'"):  # j1 used str() on a dict answer; read it back as a Python literal
            import ast
            try:
                raw = json.dumps(ast.literal_eval(raw))
            except Exception:  # noqa: BLE001
                pass
        rd = E.read_rulings(raw, len(ev["disputed"]))
        rerun = E.rerun(ev, rd["struck"]) if rd["code"] in ("", "M_TOO_MANY") else None
        row = {"role": role, "contract": addr, "tx": tx, "status": r.get("status"), "model": leader_model(tx), "code": rd["code"],
               "struck": rd["struck"], "reasons": rd["reasons"], "struck_ids": [ev["disputed"][j]["id"] for j in rd["struck"]],
               "outcome": rerun["outcome"] if rerun and rd["code"] == "" else None, "p": rerun["p"] if rerun else None, "raw": raw[:3000]}
        log(f"{row['model']:40} {row['code'] or 'ok':10} struck {len(rd['struck']):2} -> {row['outcome']}")
        return row

    with ThreadPoolExecutor(max_workers=min(6, n)) as ex:
        out["runs"] = list(ex.map(one, roles))
    out["finished"] = utc()
    (ROOT / "examples" / f"jury-{tag}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
