#!/usr/bin/env python3
"""Copy AntSeed audit files into tests/fixtures/ through GenLayer Studio, byte for byte.

This sandbox cannot reach IPFS gateways or Base, but Studio's validators can. Each file is fetched by the mirror
probe contract (contracts/tools/mirror_probe.py) in slices; every slice transaction is accepted only when the
validators fetched identical bytes, and the reassembled file must match the SHA-256 the audit publication lists.
Throwaway faucet accounts, keys in LIVE_KEY_DIR, never printed.

    python tools/mirror.py <tag> <files.json> <output dir OUTSIDE the repository>   (requirements-live.txt)

The copies are verbatim: they name seller peer ids and node IP addresses, so they never go into this repository. Turn
them into test fixtures with tools/redact.py.

files.json: [{"out": "tests/fixtures/<cid>/<path>", "url": ..., "sha256": hex or "", "size": n}
             | {"out": ..., "url": "https://mainnet.base.org", "post": "{json-rpc}", "size": n}]
"""
import base64
import gzip
import hashlib
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from studio import log, utc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CHUNK = 400000
WORKERS = 4


def main():
    tag, listfile = sys.argv[1], sys.argv[2]
    files = json.loads(Path(listfile).read_text())
    jobs = []
    for f in files:
        size = int(f.get("size") or CHUNK)
        for off in range(0, max(size, 1), CHUNK):
            jobs.append((f, off, CHUNK))
    roles = [f"m{i}" for i in range(WORKERS)]
    S.make_accounts(f"mirror-{tag}", roles, fund=60)
    code = (ROOT / "contracts" / "tools" / "mirror_probe.py").read_text()
    addrs = {}
    for r in roles:
        tx, addr, _ = S.deploy(r, code, [])
        addrs[r] = (addr, tx)
    parts, rows, lock = {}, [], threading.Lock()

    def one(ij):
        i, (f, off, ln) = ij
        role = roles[i % WORKERS]
        addr = addrs[role][0]
        try:
            if "post" in f:
                tx, r = S.send(role, addr, "post_probe", [f["url"], f["post"], off, ln])
            else:
                tx, r = S.send(role, addr, "probe", [f["url"], off, ln])
        except Exception as e:  # noqa: BLE001
            tx, r = None, {"status": "SEND_FAILED", "result": str(e)[:200]}
        res = r.get("result") if isinstance(r.get("result"), dict) else {}
        with lock:
            parts[(f["out"], off)] = res
            rows.append({"out": f["out"], "url": f["url"], "offset": off, "contract": addr, "tx": tx, "status": r.get("status"),
                         "http": res.get("status"), "size": res.get("size"), "sha256": res.get("sha256")})
        log(f"{r.get('status')} {f['out'][-60:]} @{off} size={res.get('size')}")

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        list(ex.map(one, enumerate(jobs)))
    report = {"tag": tag, "at": utc(), "contracts": addrs, "files": [], "slices": sorted(rows, key=lambda x: (x["out"], x["offset"]))}
    for f in files:
        offs = sorted(o for (out, o) in parts if out == f["out"])
        data = b"".join(base64.b64decode(parts[(f["out"], o)].get("chunk") or "") for o in offs)
        sha = hashlib.sha256(data).hexdigest()
        want = (f.get("sha256") or "").replace("sha256:", "").replace("0x", "")
        ok = (not want or sha == want) and all(parts[(f["out"], o)].get("sha256") for o in offs)
        out = Path(sys.argv[3]) / f["out"]
        out.parent.mkdir(parents=True, exist_ok=True)
        if ok and data:
            if len(data) > 100000:
                out = out.with_name(out.name + ".gz")
                out.write_bytes(gzip.compress(data, mtime=0))
            else:
                out.write_bytes(data)
        report["files"].append({"out": f["out"], "url": f["url"], "bytes": len(data), "sha256": sha, "expected": want, "ok": ok})
        log(f"{'OK ' if ok else 'BAD'} {out.name} {len(data)} {sha[:16]}")
    (ROOT / "examples" / f"mirror-{tag}.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
