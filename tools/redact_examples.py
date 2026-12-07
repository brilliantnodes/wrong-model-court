#!/usr/bin/env python3
"""Redact GenLayer Studio references in early live records whose public Studio copies hold full seller ids.

    python3 tools/redact_examples.py examples/live-l1.json examples/mirror-m1.json ...

Some early test-network runs (fetch probes, the evidence mirror, contract versions before the seller fingerprint)
stored copies of the public AntSeed evidence on GenLayer Studio, including full seller peer ids and, in one case, a
node IP address. Those Studio records cannot be deleted. So that this repository does not point to them, every Studio
transaction hash and every Studio address (contract, account, validator) in the named files is replaced by
"sha256:" + SHA-256 of its lower-case text. Anyone who holds the original value can check it against the commitment.

What this does and does not hide, stated plainly: the hashes are NOT salted. A commitment cannot be pasted into the
Studio explorer, but anyone who lists Studio's public transactions and contracts and hashes each one can match it and
find the record. So this removes the repository's direct links to those records; it does not make them unfindable.
(A salted hash would hide them only until the salt is published, and then only those holding the salt could verify.)
The first public commit of this repository (a2e7c88) still contains the original, unredacted references: the history
was not rewritten. Public Base values (AntSeed's contracts, the auditors, the audit transactions) and everything else
(results, counts, hashes of evidence) are kept as they were.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

KEEP = {"0x86b92dc48ef7c5a12de6e44409e83c8ef36657ff", "0x139ab1722a62a23371f491220902c460e9faeab2",  # AntSeed contracts
        "0x3196afc8547a80a576592451c1de685ffc7f5e1d", "0x9c5eca8b18da59175de10a1a30de5cfd11707f15",  # auditors (public)
        "0xe2702e00638940ba39f586b0400436732a7b8358b27c80a343f5dca1e1c59c62",  # the three audits' Base transactions
        "0x94663ff58c7de2b9e8d1ce8243ae444bc69582678be56f734bba3ccd3da8c111",
        "0x353e35e87116cdb716493ff2c1bdf1fc9b51ea499e323edd7816287de954a944"}
ADDR = re.compile(r"0x[0-9a-fA-F]{40}(?![0-9a-fA-F])")
TX = re.compile(r"0x[0-9a-fA-F]{64}(?![0-9a-fA-F])")
NOTE = ("Studio references redacted (tools/redact_examples.py): the public Studio records of this early run hold copies "
        "of the public evidence, including full seller ids, so every Studio transaction hash and address here is replaced "
        "by sha256 of its lower-case text (unsalted: this removes direct links, it does not stop matching by hashing Studio's "
        "public transaction list). Results and counts are unchanged.")


def commit(v: str) -> str:
    return "sha256:" + hashlib.sha256(v.lower().encode()).hexdigest()


def studio_txs(d) -> set:
    """Values in fields that hold Studio transaction hashes."""
    out = set()

    def walk(o, key=""):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)
        elif isinstance(o, str) and key in ("tx", "deploy_tx", "hash", "tx_hash", "transaction") and TX.fullmatch(o):
            out.add(o.lower())
    walk(d)
    return out


def redact(text: str, extra_txs: set) -> str:
    d = json.loads(text)
    txs = studio_txs(d) | extra_txs
    text = TX.sub(lambda m: commit(m.group(0)) if m.group(0).lower() in txs and m.group(0).lower() not in KEEP else m.group(0), text)
    text = ADDR.sub(lambda m: m.group(0) if m.group(0).lower() in KEEP else commit(m.group(0)), text)
    d = json.loads(text)
    if isinstance(d, dict):
        d = {"studio_refs": NOTE, **d}
    return json.dumps(d, indent=1, ensure_ascii=False) + "\n"


def main():
    extra = set()
    args = sys.argv[1:]
    if args and args[0].startswith("--txs="):  # a file listing other Studio tx hashes found in these records
        extra = {x.strip().lower() for x in Path(args[0][6:]).read_text().split() if x.strip()}
        args = args[1:]
    for f in args:
        p = Path(f)
        p.write_text(redact(p.read_text(), extra))
        print("redacted", f)


if __name__ == "__main__":
    main()
