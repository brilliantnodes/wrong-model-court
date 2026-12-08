# Wrong Model Court: design

Brilliant Nodes, December 2026. A GenLayer Intelligent Contract. Test GEN only. Independent demo, not endorsed by
AntSeed, Internet Court or GenLayer.

## 1. In one screen

AntSeed sells AI inference by model name. Its auditors check sellers with KBF audits: 100 to 140 numeric trivia
questions ("probes") whose answers fingerprint the advertised model. A one-sided binomial test on the number of
mismatches decides SAME or DIFF ("wrong model"), and the result is recorded on Base with the evidence on IPFS. A DIFF
never moves money (buyers get no refund). A seller can rerun the check and ask the team, and the next SAME audit clears
a DIFF going forward, but nothing undoes the lost epoch and there is no formal appeal (AntSeed docs; the results
contract has an owner-only clear).

Some mismatches are not evidence of another model. In the real audit we use (section 9), the question "Magnetic
permeability of bismuth at 20 °C in SI units" had reference answer 0.999834 (relative permeability, no unit) and the
seller answered 1.25643e-6, which is the absolute permeability in H/m (0.999834 x mu0). Other mismatches are contested
facts (the pion-nucleon sigma term, the chromosome count of a fern) or malformed questions.

Wrong Model Court is a remedy layer in the Internet Court pattern (agreed terms, escrow, a GenLayer judge, a stated
fallback):

```
open_deal(seller, peer_sha256, model, epoch, release_minutes, bond)  payable   buyer escrows the price
file_case(deal, cid, base_tx, mirror)                                payable   buyer (refund) or seller (clear); posts the bond;
                                                                               at most 3 cases per side per deal
verify(case)          evidence and eligibility, by code, strict agreement, no model
hear(case)            the jury: FAIR or UNFAIR per disputed question, then the auditor's test again
expire(case)          after a window: unverified with only outages on record -> adjourned (bond back), once per
                      side per deal; otherwise unverified -> dismissed (bond to the other side);
                      verified but no ruling, for any reason -> split
release / refund / withdraw / internet_court_summary(case)
```

The court never decides which model a seller runs. It decides whether the auditor's own evidence, with unfair
questions struck out, still supports the DIFF under the auditor's own test. It re-grades the audit whose report made
AntSeed record the DIFF (read from the same Base receipt, section 2), not the earlier auditor's evidence (section 8).

## 2. Evidence path (fetched by every validator, all hash-checked)

0. **The cited transaction itself, first.** `eth_getTransactionByHash(base_tx)` from every RPC. Base caps a
   transaction at 128 KB, so this answer is small whatever the transaction did (answers over 1 MB are ignored). Two RPCs
   must agree on where it was sent. If that is not AntseedKbfAudits, the case is NE_NOT_AUDIT_TX (dismissed, bond to
   the other side) and **no receipt or file is fetched**. Two "no such transaction" answers with none returning it give
   NE_RECEIPT. Why (third audit, M1): a receipt over 4 MB used to be skipped by every RPC, so a filer could cite a
   real but huge transaction (about 12,500 empty events, under a dollar of Base gas), have every check fail as "could
   not fetch", and get the case set aside with the bond back instead of dismissed. A transaction sent to the audit
   contract either reverts (no events, a small receipt, NE_RECEIPT "the transaction failed") or is a real audit
   (receipts of 5-8 KB). Stated assumption: auditors send audits straight to the audit contract, as all three real
   audits here do (checked on Base); an audit relayed through another contract would be dismissed.
1. **Base receipt.** `eth_getTransactionReceipt(base_tx)` by public JSON-RPC. **All five** RPCs (`mainnet.base.org`,
   `1rpc.io/base`, `base.drpc.org`, `base-rpc.publicnode.com`, `gateway.tenderly.co/public/base`) are asked, so the
   answer never depends on which answer first. Measured from a browser on 8 Dec 2026: for a transaction it does not
   know, publicnode answers HTTP 403 ("archive requests require a personal token") instead of `null`, and 1rpc
   sometimes answers HTTP 410 (otherwise `null`); the other three answer `null`. So four normally answer "no such
   transaction", and from Studio three did in every live check on the final contract ("3 RPCs report no such
   transaction"). The fifth RPC was added so that "no such transaction" stays provable by two RPCs even when those two do not answer. The parsed anchor that **two return identically** wins (two different anchors that both reach two: no
   answer). NE_RECEIPT ("no such transaction") needs two RPCs saying so **and none returning a receipt** for it, so a
   lagging node or a pruned index cannot outvote one that has the receipt. Anything else is no ruling (F_RECEIPT). Code
   takes the single `ModelAudited` log of `AntseedKbfAudits` (0x86B9...57Ff, topic 0x9a4f8d1e...): evidence hash,
   IPFS URI, model hash, auditor, epoch. The URI must be `ipfs://<cid>`. The receipt pins the block. **Before any file
   is fetched**, the event's epoch must be the deal's (else NE_EPOCH) and its model hash must be keccak-256 of the
   deal's model name (else NE_TARGET; keccak is implemented in the contract in pure Python and tested against the three
   real events). So a real audit of another epoch or model whose files are no longer served is dismissed, not taken for
   an outage. Trust assumption, stated: two RPC operators would have to collude to anchor fabricated evidence.
   **AntSeed's recorded verdict.** The same receipt holds one `ServiceAudited` log per seller (topic 0xed2e65d3...: agent
   id, service hash, auditor; verdict, report round, reports so far, reports required). AntSeed's KBF contract records a
   verdict into `AntseedVerificationResults` once `reports` reaches `required` (2 for DIFF). After the summary is
   hash-checked, code looks up the seller's agent id and service hash there and requires a log from the same auditor
   and model with verdict DIFF and `reports >= required`; otherwise NE_NOT_RECORDED. So the cited transaction is the
   one with which AntSeed recorded the DIFF. Nothing time-dependent is read (the live `serviceStatus` view changes as
   later audits arrive; the receipt does not). All three real audits used here pass with 2 of 2 reports.
2. **publication.json** at the CID: only used to find the summary's path. No hash vouches for it, so it must parse as an
   AntSeed publication (a gateway error page is skipped, never read as evidence), and **every gateway's copy is tried**
   until one names a path whose file has the on-chain hash: one gateway's stale or wrong copy cannot stop a case.
3. **Audit summary** (about 7 KB): its SHA-256 must equal the on-chain evidence hash and its `modelHash` the event's.
4. **Seller evidence file** (500 to 700 KB): SHA-256 must equal the summary's `audit.evidenceHash` for this seller. It
   holds the probes (template, tolerance, reference consensus), the match vector, the reference's calibration, the
   statistical parameters and the seller's signed raw exchanges.

Gateways: `gateway.pinata.cloud`, `ipfs.filebase.io`, `dweb.link`, `ipfs.io`, then the case's optional `mirror` (any https
prefix serving `<cid>/<path>`, normally another IPFS gateway). Measured on Studio (6 Dec 2026): a 669,930-byte seller
file fetched by every validator with identical SHA-256; after heavy use Pinata, w3s.link and nftstorage.link answered
Studio with 429 while filebase served correct bytes (`examples/fetch-probe-*.json`). The contract fetches the full
seller file; the 7 MB reference exchange files are never needed. This repository does not mirror the evidence: it names
sellers' peer ids and node addresses (section 9).

The seller is identified by **the SHA-256 of its AntSeed peer id**: a deal stores only the hash, the court matches it
against the evidence, and only the 8-character short id appears in results.

## 3. Eligibility (code, deterministic)

| code | meaning |
|---|---|
| NE_RECEIPT, NE_NOT_AUDIT_TX | no such transaction (two RPCs; or it failed, or was never mined), or a transaction not sent to AntSeed's audit contract |
| NE_NO_AUDIT_EVENT, NE_CID | no single ModelAudited event, or another CID |
| NE_SUMMARY, NE_SELLER_FILE | the files do not hold together (wrong kind, model hash, path) |
| NE_NO_SELLER, NE_TARGET, NE_EPOCH | the audit has no result for the deal's seller, model or epoch (no "any epoch"); model and epoch are checked on the Base event before any file |
| NE_NOT_DIFF | the verdict is SAME or UNDETERMINED: nothing to appeal |
| NE_NOT_RECORDED | the cited transaction's report for this seller is not a DIFF that AntSeed recorded (for example the first of the two auditor reports AntSeed needs) |
| NE_NOT_QUESTIONS | the DIFF was raised by a token or echo check (alone or with the questions): no answers to re-grade |
| NE_STATS | the seller file and the summary disagree |
| NE_REPRODUCE | the court cannot reproduce the auditor's binomial test from the evidence (counts, p0, p-value within 1e-9) |
| NE_TOO_MANY | more than 60 mismatches and the clear-DIFF shortcut does not apply |

The court first reproduces the auditor's verdict exactly, deriving every count from the raw evidence. Only then does it
strike.

## 4. The test, reimplemented (no AntSeed code copied)

From AntSeed's published rule, checked against all four real results (tests derive the counts from the raw outcomes):

* calibration: the reference answers the probes against itself. **Items whose reference answer could not be read
  (matches `[None]`) are left out, as AntSeed does** (the real gemini-4-neon audit has 140 items and selfTotal 139);
* `p0` = one-sided Clopper-Pearson upper bound (confidence from the evidence, 0.99) of `selfHamming / selfTotal`;
* `p` = P(X >= mismatches | Binomial(parsed probes, p0)); DIFF when `p < alpha` (alpha from the evidence, 0.05).

AntSeed's code is GPL-3.0; we read only its public data and documentation, and wrote the statistics ourselves.

## 5. Verification, then the hearing

**Verification** (`verify`, anyone may call within 60 minutes of filing): sections 2 to 4, by code. Validators must
return exactly the same decision, anchor and facts. Results:

* VERIFIED: the anchor and facts are stored and the 60-minute hearing window opens. **Clear-DIFF shortcut:** if the DIFF
  would still stand with the most favourable three quarters of the disputed probes struck, no ruling could change it,
  so verification settles it UPHELD by code, with no model (checked against brute force in the tests);
* NOT_ELIGIBLE: the case is dismissed (bond to the other side, the deal reopens);
* no ruling (a fetch failed): the case stays open and the window is extended by 30 minutes, at most four times.

**After a window** (`expire`, anyone may call):

* an **unverified** case where every recorded verification attempt failed only to fetch the evidence (F_* codes: an
  RPC or gateway outage) is **adjourned**: the filer's bond is returned, the deal reopens, and the next 60 minutes are
  the buyer's (the release time moves to at least then, and the seller cannot file inside that hour). Each side gets
  **one** adjournment per deal; an adjourned case still uses one of its side's three filings;
* any other unverified case is dismissed (bond to the other side). That includes a case nobody tried to verify, and a
  second outage-only case from a side that has used its adjournment;
* a **verified** case with no jury ruling splits, whatever the reason: the jury disagreed, nobody called `hear`, or a
  model or gateway outage lasted the whole hearing window (each recorded F_* hearing extends the window by 30 minutes, at most four times).
  Verified cases are never adjourned. Before the third audit they could be, and then one recorded fetch failure plus
  hearings that ended in disagreement (which leave no record) turned the stated split into an adjournment.

Why one adjournment per side (third audit, M1). With the transaction check (section 2), a fake citation is dismissed at
its first check. What is left is a genuine outage, or a real audit for the deal's own epoch and model whose files no
gateway serves any more. Neither is the filer's fault the first time, but unlimited free adjournments let a buyer hold
the seller's payment for 717 minutes at no cost (three filings, each started in the last minute, each extended four
times). Now, measured in `tests/direct/test_audit3.py`: one free adjournment, then the second case costs its bond, and
the buyer cannot file a third because its time has passed. The payment is held 418 minutes at most, 239 of them free.
The seller's matching game (refiling the moment its case is adjourned, so the buyer's extra hour passes while the deal
is disputed) is closed by the buyer's hour.

**Hearing** (`hear`, anyone may call within the hearing window):

1. Every node gathers the evidence again; it must equal what was verified.
2. Code lists the disputed probes (every mismatch) with the question, tolerance, reference answer, the seller's parsed
   answer, the seller's raw answer line (capped at 100 characters; a line with words addressed to a reviewer is
   replaced), and whether the reference gave the same answer every time in calibration.
3. Each validator's model rules every disputed probe FAIR or UNFAIR, with a reason from a closed list:
   AMBIGUOUS_QUESTION, BOTH_DEFENSIBLE, UNIT_OR_FORMAT, PARSING_ARTEFACT, REFERENCE_WRONG. The prompt says the evidence
   is data, that the seller wrote the raw lines, that the juror is not asked which model the seller runs, and "if you
   are not sure, rule FAIR". A broken entry counts as FAIR, but a reading needs valid entries for at least half the
   questions; a reading that strikes more than three quarters is not used. The prompt is sent as plain text and parsed
   by our code (a model once answered a JSON list and the runtime's JSON mode crashed the transaction).
4. **Rerun.** Code reruns the same test without the struck probes. A struck probe also leaves the reference's
   calibration if it was counted there, so striking a question the reference itself answered inconsistently lowers p0.
5. **Outcome, with a one-probe margin:** UPHELD if the DIFF still stands with one more probe struck; OVERTURNED if it
   falls even with one fewer struck (and with the strikes as given); INCONCLUSIVE otherwise, i.e. the rerun lands within
   one probe of the auditor's critical count. The margin hypotheticals keep the rerun's p0 (they do not re-derive the
   calibration for the extra or restored probe; a stated simplification).

## 6. Consensus

Both steps use `gl.vm.run_nondet_unsafe` with a custom validator (never `prompt_comparative`).

**Verification:** strict. The validator computes its own answer and accepts only the same decision, code, anchor,
facts and shortcut flag. A "could not fetch" leader is accepted only by a validator that could not fetch either.

**Hearing:**

1. the leader's result must be well formed (known decision and code, strikes sorted, in range, reasons from the list,
   at most three quarters struck, the outcome equal to its own rerun);
2. code only: its anchor and facts must equal the validator's own, its rerun and struck ids must follow from its own
   strikes on the validator's copy, and a case code upholds may not be put to a model;
3. the validator runs its own hearing with its own model;
4. **the agreement rule:**
   * **UPHELD or OVERTURNED (all the money to one side):** the validator reaches the same outcome, with a strike count
     within half the number of disputed questions (at least 2);
   * **INCONCLUSIVE (the split):** the validator's own reading is INCONCLUSIVE too. A validator whose own reading
     upholds or overturns rejects, whichever questions it struck, and so does one whose model failed; the leader
     rotates. (An earlier version also accepted a validator that had struck every question the leader struck. The
     second audit showed that this let a cautious leader that strikes only the bismuth question turn a seller's win
     into a split: every overturning reading strikes bismuth too. That path is gone.);
   * NOT_ELIGIBLE: same code on the same evidence; NO_RULING: only from a validator that could not rule either.
5. **A hearing with no consensus changes nothing; after the hearing window anyone calls `expire`, which settles
   INCONCLUSIVE: the escrow splits.**

In plain words: **when the AI jury can't agree, nobody wins outright: the money splits.** Every outcome, the split
included, needs validators that reach it with their own reading. One lead juror cannot force a split by striking more
(validators that uphold reject it) or by striking less (validators that overturn reject it). If no outcome gathers
enough validators within the hearing window, `expire` splits: then the split comes from the jury's disagreement, not
from one juror.

Why: models disagree a lot on borderline questions. On Studio, 18 readings of the real borderline case from 9 distinct
models (gemini-3.5-flash-lite gave 6 of them) struck from 0 to 17 of the 24 questions (examples/jury-j1.json, j2): of
the 14 usable readings, 2 would uphold, 7 are knife-edge (they strike only the bismuth question) and 5 would overturn.
Every reading that struck anything struck the bismuth question. The rule reduces, but does not remove, the dependence on
which validators are drawn: Studio validators are not guaranteed to run different models (in some runs two validators
ran the same model).

Appeals: GenLayer lets anyone appeal a transaction during its finality window; a larger validator set then runs the
validation again. Because every validator re-checks the leader's arithmetic and judges the outcome (or each struck
question) with its own reading, an appeal re-examines a ruling rather than rubber-stamping it. Credits are written at the
ruling and `withdraw` sends money in a later transaction, so an integrator can wait for finality before relying on it.

We considered a separate defensibility prompt (validators judge whether each of the leader's rulings is defensible) and
used the validators' own per-question readings instead: the same check, one model call, no second source of variance.

## 7. Escrow states

| deal state | how |
|---|---|
| OPEN | `open_deal`: the buyer's payment is held; the bond is at least 10% of the price (and at least 1 wei) |
| DISPUTED | `file_case` by buyer or seller (buyer only before `release_at`); the filer posts the deal's bond |
| RELEASED | `release` after `release_at`, no case: seller paid |
| REFUNDED | ruling UPHELD (or `refund` by the seller): buyer paid |
| PAID | ruling OVERTURNED: seller paid |
| SPLIT | ruling INCONCLUSIVE, or a verified case with no jury ruling in the window: half each (odd wei to the buyer) |
| back to OPEN | case dismissed (NOT_ELIGIBLE, or never verified): the bond goes to the other side; after a seller's dismissed case the next 60 minutes are the buyer's (the seller cannot file in them) |
| back to OPEN | case adjourned (unverified, every recorded attempt failed to fetch: an outage; once per side per deal): the bond goes back to the filer; the next 60 minutes are the buyer's |

**A case that can never be heard can never split.** A case citing a transaction that does not exist is dismissed at
verification (two RPCs report it missing, none returns it); a case nobody verifies is dismissed by `expire`; in both the
filer loses the bond to the other side. **Each side may file at most 3 cases per deal, counted separately**: the second
audit showed that a shared limit let a seller file three bogus cases (each dismissed in minutes) and then be released
in full, because the buyer could no longer file. With separate limits the buyer always keeps its own three filings, and
after each dismissed seller case the buyer has at least 60 more minutes. So neither side can use bogus cases to run out
the buyer's window or filings, and the seller cannot release while a case is open. Bond on a ruling: returned to the
filer when the filer wins or the result is a split; paid to the other side when the filer loses. No release or refund
while a case is open. Money invariant (tested after every call): paid in = held + credited + withdrawn.

## 8. What it does not do (stated)

* It does not refund real AntSeed USDC. It settles a buyer-held demonstration escrow in test GEN; the pattern plugs in
  where a buyer's gateway holds a budget, or as public evidence for AntSeed's owner-only status clear.
* It does not identify models. Passport (GenLayer explorer) says of its own model-family probing: "This is not a proof
  of which model sits behind an endpoint." We agree, and never ask a juror to guess.
* It re-grades one auditor's audit: the one whose report made AntSeed record the DIFF (section 2, read from the
  receipt's `ServiceAudited` log). It does not re-grade the earlier auditor's evidence, and it does not read the live
  `AntseedVerificationResults.serviceStatus` (that view moves as later audits arrive; a court decision must not depend
  on when it is read). The auditor is checked as far as AntSeed checks it: the KBF contract accepts reports only from
  approved auditors, and the court requires the event's auditor on every log it uses. The deal's epoch is fixed, so an
  old DIFF from another epoch cannot be replayed.
* It does not model AntSeed's extension rule (`kbf-extension-v2`). It appeals the test the recorded verdict states; an
  audit whose recorded numbers do not reproduce is NE_REPRODUCE.
* It does not re-ask the seller (that needs a wallet and payment on AntSeed). It re-grades the recorded evidence.
* The seller never signs the deal terms and the seller address is not tied to the AntSeed peer id: it is a demo escrow.
* Gateways are trusted for availability only; RPCs for availability and, two at a time, for the anchor. One RPC that
  falsely returns a transaction for a non-existent hash blocks NE_RECEIPT (F_RECEIPT instead), so a bogus case is
  adjourned (bond back, once per side) rather than dismissed (bond lost): a stated trade-off for never letting a
  lagging RPC dismiss a real audit. It cannot make a bogus case win.
* A real audit for the deal's own epoch and model whose files no gateway serves is treated as an outage: one free
  adjournment per side, then dismissals. We chose this over dismissing at once because a temporary IPFS outage looks
  exactly the same.
* Studio validators are a test network.

## 9. Tests and evidence

* Direct-mode tests (genlayer-test 0.29.2) on **redacted** copies of three real AntSeed audits (tests/fixtures,
  SOURCES.md, MANIFEST.json with the original hashes; peer ids masked, IP addresses removed, hash chain re-anchored, so
  file hashes differ from IPFS; a test scans every committed file and every base64 string inside for peer ids and IP
  addresses): the borderline DIFF (24 of 120, p 0.0187), a token-check DIFF (not eligible), a clear DIFF (37 of 100) and
  a SAME. Statistics against exact fractions; calibration counts derived from raw outcomes against the auditor's
  records; Clopper-Pearson against the auditor's p0; the shortcut against brute force; the two-RPC quorum; receipt
  traps; path traversal; tampered evidence; the rulings parser; margin properties; the full case lifecycle including the
  free-split and window-burning attacks from the first audit; the third audit's attacks (an oversized non-audit
  transaction, the 717-minute stall, the seller's refiling into the buyer's hour, a dead-file audit of another epoch,
  one outage hearing turning a split into an adjournment) and its four kill tests; the fourth audit's five kill tests
  (the buyer's full hour after a seller dismissal and after an adjournment, real-size transaction answers, non-200
  answers at the transaction check, a checksummed destination); the second audit's attacks (three bogus seller cases,
  a cautious lead juror, outages that cost an honest filer, RPC order, a wrong publication.json) reproduced and now
  failing; AntSeed's recorded verdict; lying gateways; consensus with lying, malformed and disagreeing leaders; prompt
  injection in seller lines; the README's offline command.
* Mutation check (`tools/mutate.py`): every mutant of a rule must fail the tests (`examples/mutation-result.txt`).
* Live runs on GenLayer Studio: `tools/live.py`, records in `examples/live-*.json`, summary in PROGRESS.md.

## 10. Internet Court, and related work (credited)

* **Internet Court** (internetcourt.org; MIT skill at github.com/internet-court/internet-court-skill). Wrong Model Court
  follows its **Adjudicated** trust level: Guarded (funds in escrow) plus an independent review path that releases or
  refunds the escrow. The deal stores its terms in that shape (trust level, contested clause, evidence, fallback).
  `internet_court_summary(case)` returns a decision **adapted from** the skill's GenLayer review interface
  (`integrations/genlayer-intelligent-contracts`): UPHELD -> revoke (score 0), OVERTURNED -> continue (100),
  INCONCLUSIVE -> escalate (50; the agreed split has already been executed, escalate marks it for any further human or
  Internet Court review), dismissed or adjourned -> continue (50: no ruling on the merits). Two adaptations, stated: an
  open case reads `pending` (not one of the five decisions), and the money has already moved when the decision is
  read. `tools/court.py bundle` prints a case as that interface's review input with every field it lists (mandateId,
  objective, authoritySummary, prohibitedActions, rubric, reviewWindow, actionReceipts, outputs, costs,
  priorDecisions); both use one mandate id, `wmc-<model>-epoch-<epoch>-<first 12 hex of the seller fingerprint>`.
  Known wording nit, left as it is to avoid a redeploy: for a case upheld by code at the records check, the decision
  text still says the verdict stands "after unfair questions were struck", although no questions were struck (the
  jury never sat).
  SKILL.md is written as a connector skill for it. AntSeed is a founding Internet Court partner and its own skill is vendored in the
  Internet Court skill. This is an independent connector, not an official Internet Court deployment.
* **Passport** (github.com/hossein6191/passport): validators probe an endpoint for model-family claims; inconclusive by
  design. Our court never probes or identifies; it re-grades an auditor's recorded evidence.
* **AI-Inference-Escrow-By-Gatewayz** (Alpaca-Network/gatewayz-genlayer): GenLayer verdicts on looping or off-task
  output release an EVM escrow. Same family (refunds for bad inference); different trigger, and not tied to AntSeed.
* **AntSeed** KBF audits, antscan.co, and its GenLayer Studio integration (AntSeed as an inference provider for
  validators).
