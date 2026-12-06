# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""Wrong Model Court fetch probe: can GenLayer validators read an AntSeed audit file from IPFS gateways?

A measurement tool, not part of the court. probe(url, offset, length) has the leader fetch the URL with
gl.nondet.web.get and return the HTTP status, the body size, the SHA-256 of the whole body and one slice of the
body (base64). A validator fetches the same URL itself and accepts only an identical answer, so an accepted
transaction shows that every node saw the same bytes. post_probe(url, body, offset, length) does the same for a JSON-RPC POST.
It stores one line per call and holds no money. Test GEN only.
"""
from genlayer import *

import base64
import hashlib
import json


def _get(url: str, offset: int, length: int, method: str, body: str) -> dict:
    try:
        if method == "POST":
            resp = gl.nondet.web.post(url, body=body, headers={"Content-Type": "application/json"})
        else:
            resp = gl.nondet.web.get(url)
        status = int(resp.status)
        raw = resp.body or b""
        if not isinstance(raw, (bytes, bytearray)):
            raw = str(raw).encode("utf-8")
    except Exception as e:  # noqa: BLE001
        return {"status": 0, "size": 0, "sha256": "", "error": str(e)[:300], "chunk": ""}
    chunk = bytes(raw[offset:offset + length]) if length > 0 else b""
    return {"status": status, "size": len(raw), "sha256": hashlib.sha256(bytes(raw)).hexdigest(), "error": "",
            "chunk": base64.b64encode(chunk).decode("ascii")}


class MirrorProbe(gl.Contract):
    log: DynArray[str]

    def __init__(self):
        pass

    def _run(self, url: str, offset: int, length: int, method: str, body: str) -> dict:
        def leader_fn() -> dict:
            return _get(url, offset, length, method, body)

        def validator_fn(res) -> bool:
            if not isinstance(res, gl.vm.Return) or not isinstance(res.calldata, dict):
                return False
            mine = _get(url, offset, length, method, body)
            theirs = res.calldata
            return all(mine.get(k) == theirs.get(k) for k in ("status", "size", "sha256", "chunk"))

        r = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
        self.log.append(json.dumps({"url": url[:200], "status": r["status"], "size": r["size"], "sha256": r["sha256"]}))
        return r

    @gl.public.write
    def probe(self, url: str, offset: int, length: int) -> dict:
        return self._run(url, offset, length, "GET", "")

    @gl.public.write
    def post_probe(self, url: str, body: str, offset: int, length: int) -> dict:
        return self._run(url, offset, length, "POST", body)

    @gl.public.view
    def count(self) -> int:
        return len(self.log)
