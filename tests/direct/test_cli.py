"""The command line, as a reviewer first meets it: the README's "Try it offline" command must work as printed (N4),
and a peer id that is not 40 hex characters is refused, never silently matched against nothing."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def readme_offline_command() -> list:
    text = (ROOT / "README.md").read_text()
    block = text.split("**Try it offline**", 1)[1].split("```bash", 1)[1].split("```", 1)[0]
    return block.replace("\\\n", " ").split()


def run(args):
    return subprocess.run([sys.executable] + args, cwd=ROOT, capture_output=True, text=True, timeout=120)


def test_readme_offline_command_is_eligible_with_the_documented_ladder():
    cmd = readme_offline_command()
    assert cmd[:3] == ["python", "tools/court.py", "check"]
    peer = cmd[cmd.index("--peer") + 1]
    assert re.fullmatch(r"[0-9a-f]{40}", peer), peer
    r = run(cmd[1:])
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("Eligible.") and "24 of 120" in r.stdout
    assert "AntSeed recorded this DIFF" in r.stdout
    assert "0: UPHELD, 1: INCONCLUSIVE, 2: INCONCLUSIVE, 3: OVERTURNED" in r.stdout


def test_cli_refuses_a_peer_id_that_is_not_40_hex():
    cmd = readme_offline_command()[1:]
    i = cmd.index("--peer") + 1
    for bad in (cmd[i] + "00", cmd[i][:-1], "z" * 40):
        r = run(cmd[:i] + [bad] + cmd[i + 1:])
        assert r.returncode != 0 and "40 hex" in r.stderr and "Eligible" not in r.stdout


def test_cli_bundle_has_the_review_input_fields():
    import json
    cmd = readme_offline_command()[1:]
    cmd[1] = "bundle"
    r = run(cmd)
    b = json.loads(r.stdout)
    for k in ("mandateId", "objective", "authoritySummary", "prohibitedActions", "rubric", "reviewWindow", "actionReceipts",
              "outputs", "costs", "priorDecisions"):
        assert k in b, k
    assert b["mandateId"].startswith("wmc-deepseek-v4-pro-epoch-34-") and len(b["outputs"]) == 24
    assert set(b["reviewWindow"]) >= {"startsAt", "endsAt"} and isinstance(b["costs"]["txCount"], int)
