#!/usr/bin/env python3
"""A small mutation check: each mutant changes one rule of the contract; the direct-mode tests must fail for every one.

    python tools/mutate.py          (in the venv from requirements-dev.txt)

Removed after the third audit as equivalent (no test can tell it apart): "model failure counted as an outage". Only an
unverified case can be adjourned now, and a verification attempt with no ruling is always a fetch failure (F_*), so
dropping the F_ condition changes nothing.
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
    ("missing receipt not refused", "    if missing >= RPC_QUORUM and not seen:", "    if False:"),
    ("missing outvotes a receipt (N8, auditor A1)", "    if missing >= RPC_QUORUM and not seen:", "    if missing >= RPC_QUORUM:"),
    ("one missing RPC is proof (auditor A2)", "    if missing >= RPC_QUORUM and not seen:", "    if missing >= 1 and not seen:"),
    ("two conflicting anchors accepted", "    if len(won) == 1:", "    if len(won) >= 1:"),
    ("publication from the first gateway only (N7)", "        if raw is not None:\n            return path, raw, True", "        return path, raw, True"),
    ("recorded-verdict check off (M2)", "        code, why = recorded(res, rc.get(\"audited\"))\n        if code:", "        code, why = recorded(res, rc.get(\"audited\"))\n        if False:"),
    ("unconfirmed report accepted (M2)", "    if required < 1 or reports < required:", "    if required < 1:"),
    ("report verdict ignored (M2)", "    if verdict != VERDICT_DIFF:", "    if False:"),
    ("report by another auditor accepted (M2)", "if \"0x\" + t[3][-40:] != auditor or _word(d, 0) != model_hash or len(d) < 320:", "if _word(d, 0) != model_hash or len(d) < 320:"),
    ("seller-file peer check removed (auditor A8)", "if not isinstance(tgt.get(\"peerId\"), str) or peer_hash(tgt[\"peerId\"]) != peer_sha or tgt.get(\"service\") != model", "if tgt.get(\"service\") != model"),
    ("calibration booleans accepted (auditor A18)", "and all(m in (0, 1) and not isinstance(m, bool) for m in c[\"matches\"])", "and all(m in (0, 1) for m in c[\"matches\"])"),
    ("injection filter off", "    if any(w in low for w in INJECTION):", "    if False:"),
    ("strike cap off", "    if len(struck) > max_strikes(n_disputed):", "    if False:"),
    # agreement
    ("band ignored", "and abs(len(mine[\"struck\"]) - len(leader[\"struck\"])) <= strike_band(", "and 0 <= strike_band("),
    ("outcome not compared", "    return (mine[\"code\"] == leader[\"code\"]\n", "    return (True\n"),
    ("split accepted from anyone", "        return mine[\"code\"] == \"INCONCLUSIVE\"\n", "        return True\n"),
    ("split accepted from an overturning validator (N2)", "        return mine[\"code\"] == \"INCONCLUSIVE\"\n", "        return mine[\"code\"] != \"UPHELD\"\n"),
    ("split accepted from an upholding validator (H1)", "        return mine[\"code\"] == \"INCONCLUSIVE\"\n", "        return mine[\"code\"] != \"OVERTURNED\"\n"),
    ("superset endorsement restored (N2)", "        return mine[\"code\"] == \"INCONCLUSIVE\"\n", "        return mine[\"code\"] == \"INCONCLUSIVE\" or set(leader[\"struck_ids\"]) <= set(mine[\"struck_ids\"])\n"),
    ("one shared strike endorses (auditor A7)", "        return mine[\"code\"] == \"INCONCLUSIVE\"\n", "        return mine[\"code\"] == \"INCONCLUSIVE\" or bool(set(leader[\"struck_ids\"]) & set(mine[\"struck_ids\"]))\n"),
    ("verify NO_RULING accepted by any validator (auditor A10)", "    if leader[\"decision\"] == \"NO_RULING\":\n        return mine[\"decision\"] == \"NO_RULING\"", "    if leader[\"decision\"] == \"NO_RULING\":\n        return True"),
    ("shortcut flag not compared at verification (auditor A15)", "keys = (\"decision\", \"code\", \"anchor\", \"facts\", \"shortcut\")", "keys = (\"decision\", \"code\", \"anchor\", \"facts\")"),
    ("hearing evidence not compared with verified (auditor A9)", "    if canon(anchor) != canon(stored.get(\"anchor\")) or canon(ev[\"facts\"]) != canon(stored.get(\"facts\")):\n        return no_ruling(\"F_RECHECK\"", "    if False:\n        return no_ruling(\"F_RECHECK\""),
    ("NOT_ELIGIBLE passes through a hearing (auditor A16)", "        return r if r[\"decision\"] == \"NO_RULING\" else no_ruling(\"F_RECHECK\"", "        return r if True else no_ruling(\"F_RECHECK\""),
    ("IC: OVERTURNED reads revoke (auditor A13)", "decision, score, why = \"continue\", 100, \"With unfair", "decision, score, why = \"revoke\", 100, \"With unfair"),
    ("IC: INCONCLUSIVE reads continue (auditor A14)", "decision, score, why = \"escalate\", 50,", "decision, score, why = \"continue\", 50,"),
    ("IC: dismissal scored by role (N9)", "decision, score, why = \"continue\", 50, \"Case dismissed: ", "decision, score, why = \"continue\", 100 if case.get(\"role\") == \"BUYER\" else 0, \"Case dismissed: "),
    ("IC: mandate id per deal (N9)", "\"mandateId\": mandate_id(deal.get(\"model\"), deal.get(\"epoch\"), deal.get(\"peer_sha256\", \"\"))", "\"mandateId\": f\"wmc-deal-{deal.get('id')}\""),
    ("leader numbers not checked", "    return canon(r) == canon(leader[\"rerun\"]) and", "    return True or"),
    ("shortcut may go to a model", "    if shortcut_upheld(ev):\n        return False  # code upholds", "    if False:\n        return False  # code upholds"),
    ("verification not strict", "    return all(canon(mine.get(k)) == canon(leader.get(k)) for k in keys)", "    return mine[\"decision\"] == leader[\"decision\"]"),
    # the escrow and the case lifecycle
    ("unverified case splits", "            self._dismiss(d, c, \"UNVERIFIED\", now)", "            self._settle(d, c, \"INCONCLUSIVE\", now)"),
    ("minimum bond off", "        min_bond = max(1, amount * MIN_BOND_PERCENT // 100)", "        min_bond = 0"),
    ("buyer window not reopened", "now + (REOPEN_MINUTES if c[\"filer\"] == d[\"seller\"] else 0)", "now"),
    ("buyer's own dismissal also reopens (auditor A3)", "now + (REOPEN_MINUTES if c[\"filer\"] == d[\"seller\"] else 0)", "now + REOPEN_MINUTES"),
    ("dismissed bond returned to the filer (auditor A4)", "        self._credit(other, int(c[\"bond\"]))\n        c[\"state\"], c[\"outcome\"], c[\"closed_at\"], c[\"bond_to\"] = \"DISMISSED\"", "        self._credit(c[\"filer\"], int(c[\"bond\"]))\n        c[\"state\"], c[\"outcome\"], c[\"closed_at\"], c[\"bond_to\"] = \"DISMISSED\""),
    ("verify extensions carried into the hearing (auditor A5)", "c[\"state\"], c[\"deadline\"], c[\"extensions\"] = \"VERIFIED\", now + HEAR_MINUTES, 0", "c[\"state\"], c[\"deadline\"] = \"VERIFIED\", now + HEAR_MINUTES"),
    ("verification after its window (auditor A11)", "        if now >= c[\"deadline\"]:\n            raise gl.vm.UserError(\"the verification window", "        if False:\n            raise gl.vm.UserError(\"the verification window"),
    ("extension doubled (auditor A17)", "            c[\"deadline\"] = c[\"deadline\"] + EXTEND_MINUTES", "            c[\"deadline\"] = c[\"deadline\"] + EXTEND_MINUTES * 2"),
    ("case cap counts both sides (N1)", "if int(d[\"filed\"][role]) >= MAX_CASES_PER_SIDE:", "if len(d[\"cases\"]) >= MAX_CASES_PER_SIDE:"),
    ("case cap off by one (auditor A12)", "if int(d[\"filed\"][role]) >= MAX_CASES_PER_SIDE:", "if int(d[\"filed\"][role]) > MAX_CASES_PER_SIDE:"),
    ("filings not counted", "        d[\"filed\"][role] = int(d[\"filed\"][role]) + 1\n", ""),
    ("outage penalised (N3)", "        outage = bool(tried) and all(", "        outage = False and all("),
    ("no attempt counts as an outage", "        outage = bool(tried) and all(", "        outage = all("),
    ("adjourned bond to the other side", "        self._credit(c[\"filer\"], int(c[\"bond\"]))\n        c[\"state\"], c[\"outcome\"], c[\"closed_at\"], c[\"bond_to\"] = \"ADJOURNED\"", "        self._credit(d[\"seller\"] if c[\"filer\"] == d[\"buyer\"] else d[\"buyer\"], int(c[\"bond\"]))\n        c[\"state\"], c[\"outcome\"], c[\"closed_at\"], c[\"bond_to\"] = \"ADJOURNED\""),
    ("adjournment gives the buyer no time", "        d[\"release_at\"] = max(d[\"release_at\"], now + REOPEN_MINUTES)\n", "        d[\"release_at\"] = d[\"release_at\"]\n"),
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
    # third audit: M3 survivors (the auditor's kill tests)
    ("adjourned case gives its filing slot back (audit 3)", "        d[\"adjourned\"][c[\"role\"]] = int(d[\"adjourned\"][c[\"role\"]]) + 1\n", "        d[\"adjourned\"][c[\"role\"]] = int(d[\"adjourned\"][c[\"role\"]]) + 1\n        d[\"filed\"][c[\"role\"]] = int(d[\"filed\"][c[\"role\"]]) - 1\n"),
    ("no-such-receipt needs three RPCs (audit 3)", "    if missing >= RPC_QUORUM and not seen:", "    if missing >= 3 and not seen:"),
    ("adjournment may shorten the release window (audit 3)", "        d[\"release_at\"] = max(d[\"release_at\"], now + REOPEN_MINUTES)\n", "        d[\"release_at\"] = now + REOPEN_MINUTES\n"),
    ("seller dismissal may shorten the release window (audit 3)", "d[\"release_at\"] = max(d[\"release_at\"], now + (REOPEN_MINUTES if c[\"filer\"] == d[\"seller\"] else 0))", "d[\"release_at\"] = (now + REOPEN_MINUTES) if c[\"filer\"] == d[\"seller\"] else max(d[\"release_at\"], now)"),
    # third audit: M1 (the transaction is checked first; epoch and model before any file; one adjournment per side)
    ("transaction check skipped (M1)", "    first = audit_tx_check(post, tx)\n    if first is None or first[\"code\"]:\n        return first\n", ""),
    ("destination not checked (M1)", "    if agreed[0] != KBF_AUDITS:", "    if False:"),
    ("one RPC decides the destination (M1)", "agreed = sorted(set(t for t in sent_to if sent_to.count(t) >= RPC_QUORUM))", "agreed = sorted(set(t for t in sent_to if sent_to.count(t) >= 1))"),
    ("no-such-transaction not refused at the transaction check (M1)", "    if absent >= RPC_QUORUM and not sent_to:", "    if False:"),
    ("no-such-transaction needs three RPCs (M1)", "    if absent >= RPC_QUORUM and not sent_to:", "    if absent >= 3 and not sent_to:"),
    ("lagging pair outvotes the transaction (M1)", "    if absent >= RPC_QUORUM and not sent_to:", "    if absent >= RPC_QUORUM:"),
    ("oversized transaction answer read (M1)", "        if int(status) != 200 or len(raw) > MAX_TX_ANSWER:", "        if int(status) != 200:"),
    ("epoch checked only after the files (M1)", "    if rc[\"epoch\"] != epoch:\n        return {\"result\": not_eligible(\"NE_EPOCH\"", "    if False:\n        return {\"result\": not_eligible(\"NE_EPOCH\""),
    ("model checked only after the files (M1)", "    if rc[\"model_hash\"] != keccak256_hex(", "    if False and rc[\"model_hash\"] != keccak256_hex("),
    ("keccak padding wrong (M1)", "    msg[-1] |= 0x80", "    msg[-1] |= 0x00"),
    ("adjournments unlimited (M1)", "        spare = int(d[\"adjourned\"][c[\"role\"]]) < MAX_ADJOURNMENTS_PER_SIDE", "        spare = True"),
    ("one adjournment shared by both sides (M1)", "        spare = int(d[\"adjourned\"][c[\"role\"]]) < MAX_ADJOURNMENTS_PER_SIDE", "        spare = int(d[\"adjourned\"][\"BUYER\"]) + int(d[\"adjourned\"][\"SELLER\"]) < MAX_ADJOURNMENTS_PER_SIDE"),
    ("adjournment not counted (M1)", "        d[\"adjourned\"][c[\"role\"]] = int(d[\"adjourned\"][c[\"role\"]]) + 1\n", ""),
    ("seller may file in the buyer's hour (M1)", "        if role == \"SELLER\" and now < int(d[\"buyer_turn_until\"]):", "        if False:"),
    ("no buyer's hour after an adjournment (M1)", "        d[\"buyer_turn_until\"] = now + REOPEN_MINUTES\n", ""),
    ("no buyer's hour after a seller dismissal (M1)", "            d[\"buyer_turn_until\"] = now + REOPEN_MINUTES  # the seller cannot refile into the buyer's hour\n", ""),
    ("IC: dismissal shows the raw code (L5)", "DISMISSED_WORDS.get(str(outcome), \"the records did not check out\")", "str(outcome)"),
    # third audit: L2 (a verified case is never adjourned)
    ("verified case adjourned again (L2)", "        if c[\"state\"] == \"FILED\" and outage and spare:", "        if outage and spare:"),
    # fourth audit: L1 survivors (the auditor's kill tests)
    ("buyer's hour after a seller dismissal halved (audit 4)", "d[\"buyer_turn_until\"] = now + REOPEN_MINUTES  # the seller", "d[\"buyer_turn_until\"] = now + REOPEN_MINUTES // 2  # the seller"),
    ("buyer's hour after an adjournment is 1 minute (audit 4)", "        d[\"release_at\"] = max(d[\"release_at\"], now + REOPEN_MINUTES)\n        d[\"buyer_turn_until\"] = now + REOPEN_MINUTES\n", "        d[\"release_at\"] = max(d[\"release_at\"], now + REOPEN_MINUTES)\n        d[\"buyer_turn_until\"] = now + 1\n"),
    ("transaction answer capped at 1 KB (audit 4)", "MAX_TX_ANSWER = 1024 * 1024 ", "MAX_TX_ANSWER = 1024 "),
    ("non-200 transaction answer read (audit 4)", "        if int(status) != 200 or len(raw) > MAX_TX_ANSWER:", "        if len(raw) > MAX_TX_ANSWER:"),
    ("destination compared case-sensitively (audit 4)", "return \"tx\", (to.lower() if isinstance(to, str) else \"\")", "return \"tx\", (to if isinstance(to, str) else \"\")"),
]


def main():
    caught = 0
    for name, a, b in MUTANTS:
        if SRC.count(a) != 1:
            print(f"SKIP {name}: pattern found {SRC.count(a)} times")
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
