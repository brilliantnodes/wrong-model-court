#!/usr/bin/env python3
"""Can Studio's validators read AntSeed audit evidence? Deploys contracts/tools/mirror_probe.py on GenLayer Studio
(studionet) and fetches each URL in a list (GET), or a JSON-RPC body (POST). Throwaway faucet account, key kept in
LIVE_KEY_DIR, never printed. Writes examples/fetch-probe-<tag>.json.

    python tools/probe.py <tag> <list.json>          (in a venv from requirements-live.txt)

list.json: [{"url": ..., "offset": 0, "length": 0}, {"url": ..., "post": "{json-rpc body}"}]
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main():
    tag, listfile = sys.argv[1], sys.argv[2]
    items = json.loads(Path(listfile).read_text())
    S.make_accounts(f"probe-{tag}", [f"p{i}" for i in range(len(items))], fund=30)
    code = (ROOT / "contracts" / "tools" / "mirror_probe.py").read_text()
    out = {"tag": tag, "started": utc(), "runs": []}
    path = ROOT / "examples" / f"fetch-probe-{tag}.json"

    def one(ii):
        i, it = ii
        role = f"p{i}"
        try:
            tx_d, addr, _res = S.deploy(role, code, [])
            if "post" in it:
                tx, r = S.send(role, addr, "post_probe", [it["url"], it["post"], int(it.get("offset", 0)), int(it.get("length", 20000))])
            else:
                tx, r = S.send(role, addr, "probe", [it["url"], int(it.get("offset", 0)), int(it.get("length", 0))])
        except Exception as e:  # noqa: BLE001
            tx_d, addr, tx, r = None, None, None, {"status": "SEND_FAILED", "result": str(e)[:300], "votes": {}}
        res = r.get("result")
        short = {k: (v if k != "chunk" else f"<{len(v)} b64 chars>") for k, v in res.items()} if isinstance(res, dict) else str(res)[:300]
        log(f"{r['status']:12} {it['url'][:100]} -> {json.dumps(short)[:300]}")
        return {"item": it, "contract": addr, "deploy_tx": tx_d, "tx": tx, "status": r["status"], "execution": r.get("execution"),
                "votes": r.get("votes"), "result": res}

    with ThreadPoolExecutor(max_workers=4) as ex:
        for row in ex.map(one, enumerate(items)):
            out["runs"].append(row)
    out["finished"] = utc()
    path.write_text(json.dumps(out, indent=1))
    log(f"written {path}")


if __name__ == "__main__":
    main()
