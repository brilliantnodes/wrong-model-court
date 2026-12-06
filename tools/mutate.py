#!/usr/bin/env python3
"""A small mutation check: each mutant changes one rule of the contract; the direct-mode tests must fail for every one.

    python tools/mutate.py          (in the venv from requirements-dev.txt)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "contracts" / "wrong_model_court.py").read_text()
MUTANTS = [
    # the statistics and the outcome rule
    ("alpha comparison", "elif p_minus >= alpha and p >= alpha:", "elif p_minus >= alpha or p >= alpha:"),
    ("margin dropped", "    if p_plus < alpha:\n        code = \"UPHELD\"", "    if p < alpha:\n        code = \"UPHELD\""),
    ("baseline kept on strike", "facts[\"self_h\"] - bad, facts[\"self_n\"] - read", "facts[\"self_h\"], facts[\"self_n\"]"),
    ("unreadable calibration counted", "self_h, self_n = sum(calib_bad), sum(calib_ok)", "self_h, self_n = sum(calib_bad), len(calib)"),
    ("unreadable calibration removed again on strike", "read = sum(calib_ok[disputed[j][\"i\"]] for j in struck)", "read = k"),
    ("shortcut order reversed", "order = sorted(range(len(disputed)), key=lambda j: (rank(j), j))", "order = sorted(range(len(disputed)), key=lambda j: (-rank(j), j))"),
    ("reproduce check off", "    if not close(p0, st.get(\"p0Cp99\")) or not close(p, st.get(\"pValueBinomial\")) or not p < alpha:", "    if not p < alpha:"),
    # eligibility and evidence
    ("token DIFFs eligible", "if flagged != [\"kbf\"] or res.get(\"questionsVerdict\") != \"DIFF\":", "if \"kbf\" not in (flagged or []):"),
    ("any epoch accepted", "    if sum_epoch != epoch:", "    if epoch and sum_epoch != epoch:"),
    ("no hash check", "        if want_sha and sha256_hex(body) != want_sha:\n            continue\n", ""),
    ("no CID check", "    if uri != \"ipfs://\" + cid:", "    if False:"),
    ("summary model hash unchecked", " or norm_hash(summary.get(\"modelHash\")) != rc[\"model_hash\"]:", ":"),
    ("one RPC is enough", "RPC_QUORUM = 2 ", "RPC_QUORUM = 1 "),
    ("missing receipt not refused", "            if missing >= RPC_QUORUM and not seen:", "            if False:"),
    ("injection filter off", "    if any(w in low for w in INJECTION):", "    if False:"),
    ("strike cap off", "    if len(struck) > max_strikes(n_disputed):", "    if False:"),
    # agreement
    ("band ignored", "and abs(len(mine[\"struck\"]) - len(leader[\"struck\"])) <= strike_band(", "and 0 <= strike_band("),
    ("outcome not compared", "    return (mine[\"code\"] == leader[\"code\"]\n", "    return (True\n"),
    ("split accepted from anyone", "        return mine[\"code\"] == \"INCONCLUSIVE\" or set(leader[\"struck_ids\"]) <= set(mine[\"struck_ids\"])", "        return True"),
    ("split without endorsement", " or set(leader[\"struck_ids\"]) <= set(mine[\"struck_ids\"])", " or True"),
    ("leader numbers not checked", "    return canon(r) == canon(leader[\"rerun\"]) and", "    return True or"),
    ("shortcut may go to a model", "    if shortcut_upheld(ev):\n        return False  # code upholds", "    if False:\n        return False  # code upholds"),
    ("verification not strict", "    return all(canon(mine.get(k)) == canon(leader.get(k)) for k in keys)", "    return mine[\"decision\"] == leader[\"decision\"]"),
    # the escrow and the case lifecycle
    ("unverified case splits", "            self._dismiss(d, c, \"UNVERIFIED\", now)", "            self._settle(d, c, \"INCONCLUSIVE\", now)"),
    ("minimum bond off", "        min_bond = max(1, amount * MIN_BOND_PERCENT // 100)", "        min_bond = 0"),
    ("buyer window not reopened", "now + (REOPEN_MINUTES if c[\"filer\"] == d[\"seller\"] else 0)", "now"),
    ("hear without verification", "        if c[\"state\"] != \"VERIFIED\":\n            raise gl.vm.UserError(f\"the case is {c['state']}\" + (", "        if c[\"state\"] not in (\"VERIFIED\", \"FILED\"):\n            raise gl.vm.UserError(f\"the case is {c['state']}\" + ("),
    ("hear after window", "        if now >= c[\"deadline\"]:\n            raise gl.vm.UserError(\"the hearing window", "        if False:\n            raise gl.vm.UserError(\"the hearing window"),
    ("extensions unbounded", "int(c.get(\"extensions\", 0)) < MAX_EXTENSIONS", "True"),
    ("model failure extends", "r[\"decision\"] == \"NO_RULING\" and r[\"code\"].startswith(\"F_\")", "r[\"decision\"] == \"NO_RULING\""),
    ("release during a dispute", "    def release(self, deal_id: int) -> dict:\n        \"\"\"After release time, with no case open, the seller is paid (anyone may call).\"\"\"\n        now = self._tick()\n        d = self._deal(deal_id)\n        if d[\"state\"] != \"OPEN\":", "    def release(self, deal_id: int) -> dict:\n        \"\"\"After release time, with no case open, the seller is paid (anyone may call).\"\"\"\n        now = self._tick()\n        d = self._deal(deal_id)\n        if d[\"state\"] not in (\"OPEN\", \"DISPUTED\"):"),
    ("refund during a dispute", "            raise gl.vm.UserError(\"only the seller can refund\")\n        if d[\"state\"] != \"OPEN\":", "            raise gl.vm.UserError(\"only the seller can refund\")\n        if d[\"state\"] not in (\"OPEN\", \"DISPUTED\"):"),
    ("bond to winner swapped", "bond_to = filer if filer == buyer else other", "bond_to = other if filer == buyer else filer"),
    ("split rounding", "pay = [(seller, half), (buyer, amount - half)]", "pay = [(seller, amount - half), (buyer, half)]"),
    ("buyer may file late", "if me == d[\"buyer\"] and now >= d[\"release_at\"]:", "if False:"),
    ("withdraw not zeroed", "        self.credits[k] = u256(0)\n", ""),
]


def main():
    caught = 0
    for name, a, b in MUTANTS:
        if a not in SRC:
            print(f"SKIP {name}: pattern not found")
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
            f.write(SRC.replace(a, b, 1))
        env = dict(os.environ, WMC_CONTRACT=f.name)
        r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "tests/direct"], cwd=ROOT, env=env, capture_output=True, text=True)
        ok = r.returncode != 0
        caught += ok
        print(f"{'caught' if ok else 'SURVIVED'}  {name}")
        os.unlink(f.name)
    print(f"{caught} of {len(MUTANTS)} mutants caught")


if __name__ == "__main__":
    main()
