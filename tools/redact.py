#!/usr/bin/env python3
"""Build the redacted, re-anchored test fixtures from original AntSeed audit files.

    python3 tools/redact.py <originals dir> tests/fixtures

The originals (byte-exact copies of public IPFS files and Base receipts, laid out <cid>/<path> and base/receipt-<tx>.json)
are NOT kept in this repository: they name seller peer ids and node IP addresses. This tool writes copies where:

  * every 40-hex peer id (seller or buyer) becomes its first 8 characters followed by 32 zeros; public auditor
    addresses and contract addresses are kept;
  * every IPv4 address except 127.0.0.1 becomes 0.0.0.0; seller display names are blanked; AntSeed agent ids are
    replaced by stand-ins (1001, 1002, ... in the order of the real ids), the same in every file and receipt;
  * signed preimages and other opaque base64 blobs are emptied; HTTP request and response bodies are decoded,
    redacted the same way and re-encoded (the seller's answers stay readable);
  * the hash chain is re-anchored so the court's checks still run: each summary's seller entry gets the SHA-256 of
    the redacted seller file, and each Base receipt keeps only the ModelAudited log, with its evidence hash replaced by
    the SHA-256 of the redacted summary.

Redaction changes every file hash. tests/fixtures/MANIFEST.json lists, per file, the original SHA-256 (the one the
publication and Base record, so anyone can verify the originals against IPFS) and the redacted SHA-256.
"""
import base64
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

KEEP_ADDR = {"3196afc8547a80a576592451c1de685ffc7f5e1d", "9c5eca8b18da59175de10a1a30de5cfd11707f15",  # auditors (public)
             "86b92dc48ef7c5a12de6e44409e83c8ef36657ff", "139ab1722a62a23371f491220902c460e9faeab2"}  # AntSeed contracts
HEX40 = re.compile(r"(?<![0-9a-fA-Fx])([0-9a-fA-F]{40})(?![0-9a-fA-F])")
IPV4 = re.compile(r"\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b")
KBF = "0x86b92dc48ef7c5a12de6e44409e83c8ef36657ff"
MODEL_AUDITED = "0x9a4f8d1e4b94f34fe4401b1e08d52a400df320aaf9c6e156d12f096ec462e4ea"
SERVICE_AUDITED = "0xed2e65d3c47e4aba869834afd5d2c8bc389b8d3b74b172738a8b09a8b561d020"
AGENTS = {}  # real agent id (int) -> stand-in (int), filled by main() before anything is written


def fake_agent(v) -> str:
    try:
        return str(AGENTS[int(v)])
    except Exception:  # noqa: BLE001
        return "0"


def mask_id(h: str) -> str:
    return h if h.lower() in KEEP_ADDR else h[:8].lower() + "0" * 32


def redact_text(t: str) -> str:
    t = HEX40.sub(lambda m: mask_id(m.group(1)), t)
    return IPV4.sub(lambda m: m.group(0) if m.group(0) == "127.0.0.1" else "0.0.0.0", t)


def redact_obj(o, key=""):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("displayName",):
                out[k] = "[redacted]"
            elif k == "agentId":
                out[k] = fake_agent(v)
            elif k == "bodyBase64" and isinstance(v, str):
                try:
                    out[k] = base64.b64encode(redact_text(base64.b64decode(v).decode("utf-8")).encode("utf-8")).decode("ascii")
                except Exception:  # noqa: BLE001
                    out[k] = ""
            elif "base64" in k.lower() and isinstance(v, str):
                out[k] = ""
            else:
                out[k] = redact_obj(v, k)
        return out
    if isinstance(o, list):
        return [redact_obj(v, key) for v in o]
    if isinstance(o, str):
        return redact_text(o)
    return o


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def dump(o) -> bytes:
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def read(p: Path) -> bytes:
    return gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()


def write(p: Path, b: bytes):
    p.parent.mkdir(parents=True, exist_ok=True)
    if len(b) > 100000:
        (p.parent / (p.name + ".gz")).write_bytes(gzip.compress(b, mtime=0))
    else:
        p.write_bytes(b)


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    manifest = {"note": "original_sha256 is the hash recorded by the audit publication and Base; redacted_sha256 is the "
                        "test copy's. Original paths contain the full seller peer id; open publication.json inside the CID "
                        "to find them.", "files": []}
    receipts = {p.name[len("receipt-"):-len(".json")]: p for p in (src / "base").glob("receipt-*.json")}
    real = set()
    for cid_dir in (d for d in src.iterdir() if d.is_dir() and d.name.startswith("baf")):
        pub = json.loads(read(cid_dir / "publication.json"))
        for r in json.loads(read(cid_dir / pub["evidencePath"])).get("results") or []:
            real.add(int(r["agentId"]))
    for p in receipts.values():
        for lg in json.loads(read(p))["result"]["logs"]:
            if lg["address"].lower() == KBF and lg["topics"][0].lower() == SERVICE_AUDITED:
                real.add(int(lg["topics"][1], 16))
    AGENTS.update({a: 1001 + i for i, a in enumerate(sorted(real))})
    for cid_dir in sorted(d for d in src.iterdir() if d.is_dir() and d.name.startswith("baf")):
        cid = cid_dir.name
        pub = json.loads(read(cid_dir / "publication.json"))
        summary_path = pub["evidencePath"]
        summary = json.loads(read(cid_dir / summary_path))
        orig_summary_sha = sha(read(cid_dir / summary_path))
        new_hashes = {}
        for f in cid_dir.rglob("evidence.json*"):
            rel = str(f.relative_to(cid_dir)).removesuffix(".gz")
            if "/sellers/" not in rel:
                continue
            raw = read(f)
            red = dump(redact_obj(json.loads(raw)))
            new_rel = redact_text(rel)
            write(dst / cid / new_rel, red)
            new_hashes[new_rel] = sha(red)
            manifest["files"].append({"cid": cid, "role": "seller evidence", "path": new_rel, "original_sha256": sha(raw),
                                      "redacted_sha256": sha(red), "original_bytes": len(raw)})
        rsum = redact_obj(summary)
        sum_dir = summary_path.rsplit("/", 1)[0]
        for r in rsum.get("results") or []:
            p = r.get("audit", {}).get("evidencePath", "")
            parts = [x for x in sum_dir.split("/") if x]
            for seg in p.split("/"):
                if seg == "..":
                    parts.pop()
                else:
                    parts.append(seg)
            target = "/".join(parts)
            if target in new_hashes:
                r["audit"]["evidenceHash"] = "0x" + new_hashes[target]
            else:
                r["audit"]["evidenceHash"] = "0x" + "0" * 64  # a seller file not kept in the fixtures
        sum_bytes = dump(rsum)
        write(dst / cid / summary_path, sum_bytes)
        manifest["files"].append({"cid": cid, "role": "audit summary", "path": summary_path, "original_sha256": orig_summary_sha,
                                  "redacted_sha256": sha(sum_bytes)})
        rpub = redact_obj(pub)
        for f in rpub.get("files", []):
            if f["path"] in new_hashes:
                f["sha256"] = "sha256:" + new_hashes[f["path"]]
            elif f["path"] == summary_path:
                f["sha256"] = "sha256:" + sha(sum_bytes)
        pub_bytes = dump(rpub)
        write(dst / cid / "publication.json", pub_bytes)
        manifest["files"].append({"cid": cid, "role": "publication", "path": "publication.json",
                                  "original_sha256": sha(read(cid_dir / "publication.json")), "redacted_sha256": sha(pub_bytes)})
        # the receipt that published this CID, re-anchored to the redacted summary
        for tx, p in receipts.items():
            j = json.loads(read(p))
            logs = [lg for lg in j["result"]["logs"] if lg["address"].lower() == KBF and lg["topics"][0].lower() == MODEL_AUDITED]
            if not logs or "ipfs://" + cid not in bytes.fromhex(logs[0]["data"][2:]).decode("latin1"):
                continue
            lg = dict(logs[0])
            assert lg["data"][2:66] == orig_summary_sha, "the receipt does not anchor this summary"
            lg["data"] = "0x" + sha(sum_bytes) + lg["data"][66:]
            kept = [lg]  # ModelAudited first (log order does not matter to the court)
            for x in j["result"]["logs"]:
                if x["address"].lower() == KBF and x["topics"][0].lower() == SERVICE_AUDITED:
                    x = dict(x, topics=[x["topics"][0], "0x%064x" % AGENTS[int(x["topics"][1], 16)]] + x["topics"][2:])
                    kept.append(x)
            j["result"]["logs"] = kept
            j["result"]["logsBloom"] = "0x" + "0" * 512
            rb = dump(j)
            write(dst / "base" / p.name, rb)
            manifest["files"].append({"cid": cid, "role": "Base receipt (re-anchored: only the KBF audit logs kept, evidence hash and agent ids replaced)",
                                      "path": "base/" + p.name, "base_tx": tx, "original_evidence_hash": orig_summary_sha,
                                      "original_sha256": sha(read(p)), "redacted_sha256": sha(rb)})
    (dst / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(f"{len(manifest['files'])} files written to {dst}")


if __name__ == "__main__":
    main()
