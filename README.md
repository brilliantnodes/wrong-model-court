# Wrong Model Court

**Live page: https://brilliantnodes.github.io/wrong-model-court/**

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
   file store and checks every file's fingerprint. Before it fetches any file, it checks that the blockchain record
   the filer cites really is an AntSeed audit, for the deal's week and model. It also checks that AntSeed really
   recorded the verdict with this audit (AntSeed needs two auditors to agree). A case that points at a record that does
   not exist, or at a record that is not an AntSeed audit, or that nobody gets checked within the hour, is thrown out,
   and whoever filed it loses their deposit to the other side. If the records can't be read because the gateways are
   down the whole time, the case is set aside and the deposit goes back, once per side per deal; the next hour is then
   the buyer's alone to file again. A second case from the same side that again can't be checked is thrown out.
2. **The AI jury re-checks only the questions the seller got "wrong"**, one by one: was the question clear, or could a
   fair person answer it differently?
3. **The court strikes the unfair questions and reruns the auditor's own maths.**
4. **It pays out:** the verdict stands (buyer refunded), the verdict falls (seller paid), or it is too close to call
   (the money is split).

**When the AI jury can't agree, nobody wins outright: the money splits.** Paying everything to one side needs several
validators to reach that answer on their own. A split needs that too: the other validators must reach the split with
their own reading. So one lead juror can't force a split, whether it strikes more questions than the others or fewer.

Each side can file at most three cases per deal. The seller's cases never count against the buyer's, so a seller can't
file fake cases to use up the limit and lock the buyer out. After a seller's case is thrown out or set aside, the next
hour belongs to the buyer: the seller can't file again inside it.

The jury never tries to guess which AI a seller is running. Nobody can tell that reliably from text. It only checks
whether the auditor's grading was fair. Audits that flagged a seller for other reasons (how it counts words, whether it
repeats text back) have no answers to re-check, so the court dismisses them.

## Live on the final contract (GenLayer Studio, 7 Dec 2026)

Contract `0x489D389c18eeD0D7f8095A8C60b0103e552830d0` (code SHA-256 `a0968e9c…`, byte-for-byte the file in this
repository, checked against Studio's deploy record). Each row is a real AntSeed audit; deposits were 1 test GEN on a
5 test GEN payment. Every test GEN paid in was paid out and withdrawn: nothing is left held.

| real audit | what happened |
|---|---|
| Borderline (Seller A): 24 of 120 answers marked wrong | **Too close to call: the money split.** On the first hearing the lead validator's AI found one question unfair (the bismuth question, answered in other units), which leaves the verdict one question from the line. Two other validators reached the split on their own reading; two were idle. |
| Clear (Seller B): 37 of 100 wrong, the seller asked to be cleared | **Verdict upheld, buyer refunded**, by code at the records check: no ruling on any question could change it. |
| Flagged for word counting (Seller A), not questions | **Dismissed**: nothing to re-check. The deal reopened, was released to the seller after its hour, and the seller withdrew. |
| Attack: the seller cites a blockchain record that does not exist, to block the buyer's refund | **Dismissed** at the records check (three blockchain gateways report no such record, none returns it); the buyer got the seller's deposit, then filed the real audit and was refunded. |
| Attack: the seller files three such cases to use up the case limit | **All three dismissed**, each at its first check. The seller's attempt to refile at once was refused ("this hour is the buyer's"), so the three took two hours, and a fourth filing was refused. The buyer still filed the real audit and was refunded: it withdrew 9 test GEN (the payment, the seller's three deposits and its own). |
| **New attack (third audit):** the buyer cites a real blockchain record with a large record (266 events) that is not an AntSeed audit, hoping to have it "set aside" and keep its deposit | **Dismissed at once**: the court asked only for the record's short header, saw it was sent elsewhere ("it is not an AntSeed audit") and never read the large part. The buyer's deposit went to the seller; the buyer then filed the real audit and was refunded. |

The borderline case is the hard one. Over all versions of the contract it has now been ruled overturned five times and
split three times, and some hearings reached no agreement: the AI jury's answer depends on which validators are drawn,
which is why every outcome needs several of them. Every transaction is listed in [PROGRESS.md](PROGRESS.md).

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

- **Web page:** https://brilliantnodes.github.io/wrong-model-court/ (GitHub Pages, from `docs/`). It shows the real
  borderline case, a "be the jury" panel that recomputes the verdict as you strike questions, the live results, and a
  "read a case live" box that asks GenLayer Studio for any case on the final contract straight from your browser.
- **For AI agents:** [`SKILL.md`](SKILL.md), written as an Internet Court connector skill.
- **Command line:** `python tools/court.py check ...` shows whether an audit can be appealed, and which questions would
  go to the jury, before anyone pays a deposit. Then `deal`, `file`, `verify`, `hear`, `expire`, `withdraw`, `show`.

**Try it offline** (no account, no network; the test copies have the seller ids masked):

```bash
python tools/court.py check --offline tests/fixtures --epoch 34 --model deepseek-v4-pro \
  --cid bafybeiarrgylxxcdizxbrnrwewattjktd5yohxc3ujzkmb26cyabutdtvm \
  --tx 0xe2702e00638940ba39f586b0400436732a7b8358b27c80a343f5dca1e1c59c62 \
  --peer 472f691400000000000000000000000000000000
```

## Honest limits

- This settles a **demonstration escrow** with test tokens. It is a pattern for a remedy layer, not a real AntSeed
  refund.
- It re-grades **one auditor's audit**: the one whose report made AntSeed record the verdict (the court reads that
  from the same blockchain record). The other auditor's evidence is not re-graded. It does not re-ask the seller
  questions.
- The jury's answer can still depend on which validators are drawn; the rules reduce that, they do not remove it.
  The AI model names we report are each validator's main model as GenLayer Studio lists it. Studio lets a validator
  fall back to another model if its main one fails, and that does happen: where Studio's usage record shows a
  fallback, we say so.
- Outages, stated exactly. A gateway or blockchain-gateway outage **before** the records are checked delays a case but
  does not decide it: the case is set aside and the deposit returned, once per side per deal. A second such case from
  the same side is thrown out (deposit lost), so a long outage can cost a deposit: file early. **After** the records
  are checked, no ruling within the hearing window ends in the split, whatever the reason: the jury disagreed, or the
  AI models or the gateways were down for the whole window. So an AI-model outage for a whole hearing window does decide
  the case: as a split.
- Once a case's records are checked, someone must call the hearing within the hour. If nobody does, the money splits.
  Anyone can call the hearing, so buyers should watch their deals.
- The worst delay a buyer can cause with real outages: about 4 hours for free (one set-aside), about 7 hours in all, and
  the second case costs its deposit (before the third audit's fix: about 12 hours, all free). A fake citation no longer
  delays anything: it is thrown out at its first check.
- One misbehaving blockchain gateway can turn a fake case's dismissal into a set-aside (the faker gets the deposit back
  instead of losing it, once); two colluding gateways could anchor invented evidence, or block a real case, which can
  cost a second filing's deposit. Neither can make a case citing a record that does not exist win. One of the five
  gateways (publicnode) refuses, rather than answers "no such record", for records it does not know; the other four
  normally answer (three did from Studio in every live check), and two are enough.
- The court assumes AntSeed's auditors send their audits straight to AntSeed's audit contract (true of every audit we
  checked). An audit sent through another contract would be thrown out as "not an AntSeed audit".
- The test copies of the evidence are redacted (seller ids masked, network addresses removed), so their fingerprints
  differ from the originals; `tests/fixtures/MANIFEST.json` lists the original fingerprints so anyone can check them.
- Sellers are called Seller A and Seller B; their 8-character AntSeed short ids appear only in fine print and in the
  evidence files. The contract stores only a fingerprint of the seller's id. We do not say any seller cheated or was
  cheated.
- Early test-network records (before the seller fingerprint) hold copies of the public evidence with full seller ids,
  and cannot be deleted. This repository replaces their transaction hashes with unsalted SHA-256 commitments: that
  removes the links, but anyone can still match them by hashing Studio's public transaction list. The first public
  commit (a2e7c88) still contains the original references; the history was not rewritten.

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
`open_deal` (bond at least 10% of the price) → `file_case` (at most 3 per side per deal; the seller cannot file in the
buyer's hour after a dismissed seller case or any adjournment) → `verify` (code only, strict agreement. First
`eth_getTransactionByHash` from all five Base RPCs: two must agree the transaction was sent to AntseedKbfAudits
0x86B92DC48EF7c5a12de6e44409E83C8EF36657Ff, else NE_NOT_AUDIT_TX; then the receipt: two must return the same one; "no
such transaction" needs two saying so and none returning it. The `ModelAudited` event gives the evidence hash, the
`ipfs://` CID, the epoch and the model hash, and the epoch and keccak-256 model hash must match the deal before any file
is fetched; the same receipt's `ServiceAudited` event for the seller must show a recorded DIFF (reports >= required);
the summary's SHA-256 must equal the evidence hash, trying every gateway's publication.json; the seller file's SHA-256
must equal the summary's entry; eligibility; clear DIFFs upheld by code) → `hear` (FAIR/UNFAIR per question, rerun) →
settle, or `expire` after the window (unverified with only fetch failures on record: adjourned, bond back, once per side
per deal; other unverified: dismissed, bond to the other side; verified: split). Test: p0 = one-sided Clopper-Pearson
upper bound (0.99) of the reference's readable calibration mismatch rate; p = P(X >= mismatches | Binomial(parsed,
p0)); DIFF when p < alpha (0.05); outcome with a one-probe margin. Agreement: every outcome needs validators whose own
reading reaches it (decisive outcomes also with strike counts within half the disputed questions). Tests: `pytest
tests/direct` (458 tests, genlayer-test 0.29.2; `tools/mutate.py`: 96 of 96 mutants caught,
`examples/mutation-result.txt`). Studio tools in `tools/` (genlayer-py 0.19.2; `tools/live.py` resumes after an
interruption). Sellers: Seller A is AntSeed short id 472f6914, Seller B 4ae1f7ab. Design: DESIGN.md. Licence: MIT
(fixtures: see tests/fixtures/NOTICE).</sub>
