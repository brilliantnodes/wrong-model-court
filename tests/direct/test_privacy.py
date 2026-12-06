"""The repository must not republish seller peer ids or node IP addresses (tests/fixtures/SOURCES.md). Every committed
text file, the fixtures and every base64 string inside them are scanned."""
import base64
import gzip
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEX40 = re.compile(r"(?<![0-9a-fA-Fx@])([0-9a-fA-F]{40})(?![0-9a-fA-F])")  # "@<sha>": pinned CI actions
IPV4 = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")
B64 = re.compile(r'"([A-Za-z0-9+/=]{60,})"')
PUBLIC = {"3196afc8547a80a576592451c1de685ffc7f5e1d", "9c5eca8b18da59175de10a1a30de5cfd11707f15",
          "86b92dc48ef7c5a12de6e44409e83c8ef36657ff", "139ab1722a62a23371f491220902c460e9faeab2"}
SKIP = {".git", "node_modules", "__pycache__", ".venv", "fonts"}


def files():
    for p in ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP) and p.name != "cases.local.json":
            yield p


def leaks(text: str) -> set:
    out = {h for h in HEX40.findall(text) if h.lower() not in PUBLIC and not h.endswith("0" * 32)}
    out |= {ip for ip in IPV4.findall(text) if ip not in ("127.0.0.1", "0.0.0.0")}
    return out


def test_no_peer_ids_or_ip_addresses_anywhere():
    found = {}
    for p in files():
        b = p.read_bytes()
        if p.suffix == ".gz":
            b = gzip.decompress(b)
        if p.suffix in (".woff2", ".png", ".ico"):
            continue
        t = b.decode("utf-8", "replace")
        bad = leaks(t) | leaks(str(p.relative_to(ROOT)))
        for s in B64.findall(t):
            try:
                bad |= leaks(base64.b64decode(s).decode("utf-8", "replace"))
            except Exception:
                pass
        if bad:
            found[str(p.relative_to(ROOT))] = sorted(bad)[:3]
    assert not found, found


def test_masked_ids_still_drive_the_court():
    from tests.direct.common import P472, P4AE
    assert P472.endswith("0" * 32) and P4AE.endswith("0" * 32)
