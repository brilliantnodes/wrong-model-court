# Wrong Model Court

**An appeal court for AI "wrong model" verdicts, on GenLayer.** Brilliant Nodes, December 2026.

Independent demo, not affiliated with or endorsed by AntSeed, Internet Court or GenLayer. It moves only test tokens
(test GEN on GenLayer's free test network), never real money.

## The problem, in plain words

AntSeed is a marketplace where you pay other people's computers to run an AI model you choose by name. To catch
sellers who quietly serve a cheaper model, AntSeed's auditors ask each seller a hundred or more trivia questions with
number answers and compare the answers with the real model's usual answers. Too many differences, and the seller is
publicly marked **"wrong model"**.

Two things are missing:

- **No money moves.** A buyer who paid for the real model gets nothing back.
- **No fair appeal.** Some "wrong" answers are not wrong. In one real audit the question was *"magnetic permeability of
  bismuth in SI units"*. The expected answer was 0.999834 (a ratio with no unit). The seller answered 0.00000125643,
  which is the same property measured in SI units (henries per metre). Other questions have answers that reference
  books disagree on. A seller can ask AntSeed's team, and a later clean audit clears the mark from then on, but nothing
  undoes the lost week or pays anyone back.

As of 6 Dec 2026, antscan.co shows 192 audits recorded and 86 services whose latest result is "wrong model".

## What Wrong Model Court does

A buyer puts the payment in a holding account (an escrow) on GenLayer, a blockchain whose validators can run AI. If one
of AntSeed's audits says "wrong model", the buyer can ask for a refund, or the seller can ask to be cleared. Then:

1. **The court checks the records first.** It reads the auditor's own records from the public blockchain and the public
   file store and checks every file's fingerprint. A case that points at records that do not exist, or that nobody gets
   checked within the hour, is thrown out, and whoever filed it loses their deposit to the other side.
2. **The AI jury re-checks only the questions the seller got "wrong"**, one by one: was the question clear, or could a
   fair person answer it differently?
3. **The court strikes the unfair questions and reruns the auditor's own maths.**
4. **It pays out:** the verdict stands (buyer refunded), the verdict falls (seller paid), or it is too close to call
   (the money is split).

**When the AI jury can't agree, nobody wins outright: the money splits.** Paying everything to one side needs several
validators to reach that answer on their own. A split also needs more than one juror: the others must either reach the
split themselves or have found every question the lead juror struck unfair too.

The jury never tries to guess which AI a seller is running. Nobody can tell that reliably from text. It only checks
whether the auditor's grading was fair. Audits that flagged a seller for other reasons (how it counts words, whether it
repeats text back) have no answers to re-check, so the court dismisses them.

## Live on the final contract (GenLayer Studio, 6 Dec 2026)

Contract `0x68ea5832eCcf437C1Da5fc02e76B5cbA6cac2D73` (code SHA-256 `b3083f80…`, the file in this repository):

| real audit | what happened |
|---|---|
| Borderline: 24 of 120 answers marked wrong | **Verdict overturned, seller paid.** The lead validator's AI found 16 of the 24 questions unfair; two validators running two other AIs reached the same outcome on their own reading. |
| Clear: 37 of 100 wrong | **Verdict upheld, buyer refunded**, by code at the records check: no ruling on any question could change it. |
| Flagged for word counting, not questions | **Dismissed**: nothing to re-check. |
| Attack: the seller files a case pointing at a blockchain record that does not exist, to block the buyer's refund | **Dismissed** at the records check (two independent blockchain gateways report no such record); the buyer got the seller's deposit, then filed the real audit and was refunded. |

Every transaction is listed in [PROGRESS.md](PROGRESS.md). Earlier versions of the contract ruled the same borderline
case three ways (overturned three times, a split once, no agreement once): the AI jury's answer depended on which
validators were drawn, which is why the rules changed.

## What we found on real data

- The court reproduces the auditor's statistics exactly on all four real audit results we tested, counting the
  auditor's records itself (including one audit where the reference model's answer to one question was unreadable,
  which AntSeed leaves out).
- On the borderline audit, about 11 of the 24 "wrong" answers look ambiguous or contested to us. Striking 3 of them is
  enough for the verdict to fall under the auditor's own rule; striking 1 or 2 leaves it too close to call.
- **AI jurors disagree a lot.** We sent the same 24 questions to 18 validators, which ran 9 different AI models (one
  model gave 6 of the 18 readings). They struck anything from none to 17 questions, but every one that struck anything
  struck the bismuth question.

## Try it

- **Web page:** `docs/index.html` (ready for GitHub Pages): the real borderline case, a "be the jury" panel that
  recomputes the verdict as you strike questions, and the live results.
- **For AI agents:** [`SKILL.md`](SKILL.md), written as an Internet Court connector skill.
- **Command line:** `python tools/court.py check ...` shows whether an audit can be appealed, and which questions would
  go to the jury, before anyone pays a deposit. Then `deal`, `file`, `verify`, `hear`, `expire`, `withdraw`, `show`.

**Try it offline** (no account, no network; the test copies have the seller ids masked):

```bash
python tools/court.py check --offline tests/fixtures --epoch 34 --model deepseek-v4-pro \
  --cid bafybeiarrgylxxcdizxbrnrwewattjktd5yohxc3ujzkmb26cyabutdtvm \
  --tx 0xe2702e00638940ba39f586b0400436732a7b8358b27c80a343f5dca1e1c59c62 \
  --peer 472f69140000000000000000000000000000000000
```

## Honest limits

- This settles a **demonstration escrow** with test tokens. It is a pattern for a remedy layer, not a real AntSeed
  refund.
- It reviews **one auditor's audit** as published. AntSeed only records "wrong model" after a second auditor agrees;
  the court does not read that combined record. It does not re-ask the seller questions.
- The jury's answer can still depend on which validators are drawn; the rules reduce that, they do not remove it.
- The test copies of the evidence are redacted (seller ids masked, network addresses removed), so their fingerprints
  differ from the originals; `tests/fixtures/MANIFEST.json` lists the original fingerprints so anyone can check them.
- Sellers are shown by shortened ids; the contract stores only a fingerprint of the seller's id. We do not say any
  seller cheated or was cheated.

## Credits and related work

- **AntSeed** (antseed.com) for public audits and evidence, and **antscan.co** for the index. We reimplemented the
  published statistical rule; no AntSeed (GPL-3.0) code is copied.
- **Internet Court** (internetcourt.org; open MIT skill at github.com/internet-court): agreed terms, escrow and a
  GenLayer judge. Wrong Model Court follows its "Adjudicated" level and decision format (DESIGN.md section 10). AntSeed
  is one of its founding partners.
- **Passport** (model-family probing on GenLayer), whose own disclaimer is why this court never identifies models.
- **AI-Inference-Escrow-By-Gatewayz** (inference escrow released by GenLayer verdicts on output quality): same family,
  different trigger.

---

<sub>Fine print. GenLayer Studio is GenLayer's hosted test network; test GEN has no value. Contract:
`contracts/wrong_model_court.py` (Python Intelligent Contract, `gl.vm.run_nondet_unsafe` with custom validators). Steps:
`open_deal` (bond at least 10% of the price) → `file_case` → `verify` (code only, strict agreement: two Base RPCs must
return the same receipt; the `ModelAudited` event of AntseedKbfAudits 0x86B92DC48EF7c5a12de6e44409E83C8EF36657Ff gives the
evidence hash and `ipfs://` CID; the summary's SHA-256 must equal it; the seller file's SHA-256 must equal the summary's
entry; eligibility; clear DIFFs upheld by code) → `hear` (FAIR/UNFAIR per question, rerun) → settle, or `expire` after
60 minutes (unverified: dismissed, bond to the other side; verified: split). Test: p0 = one-sided Clopper-Pearson upper
bound (0.99) of the reference's readable calibration mismatch rate; p = P(X >= mismatches | Binomial(parsed, p0)); DIFF
when p < alpha (0.05); outcome with a one-probe margin. Agreement: decisive outcomes need validators that reach them
(strike counts within half the disputed questions); a leader's INCONCLUSIVE needs validators whose own reading is
INCONCLUSIVE or includes every question the leader struck. Tests: `pytest tests/direct` (381 tests, genlayer-test
0.29.2; `tools/mutate.py`: 36 of 36 mutants caught). Studio tools in `tools/` (genlayer-py 0.19.2). Design: DESIGN.md.
Licence: MIT (fixtures: see tests/fixtures/NOTICE).</sub>
