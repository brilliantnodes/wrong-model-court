# Progress (times in UTC)

A public log of how the build went, including what did not work. Full records of every live transaction are in
`examples/` (redacted: no seller peer ids).

## Sunday 6 December 2026

### Building and first evidence (15:52 to 17:00)

- Read antscan.co (192 audits recorded, 86 services with a latest "wrong model" result) and its public index of audits.
  In the epochs 32 to 34 summaries, 34 of 38 "wrong model" results came from the question test and 4 from the
  tokenizer pre-check alone.
- Found the borderline real case: deepseek-v4-pro, seller 472f6914, epoch 34, 24 of 120 answers mismatched, p 0.0187
  against the 0.05 limit. About 11 of the 24 look ambiguous or contested to us (tests/fixtures/SOURCES.md); the clearest
  is the bismuth permeability question, answered in SI units.
- Measured on GenLayer Studio: every validator fetched the 669,930-byte seller file from an IPFS gateway with the same
  SHA-256, and a JSON-RPC call to Base worked (`examples/fetch-probe-r1.json`). So the contract reads the evidence
  itself, by IPFS address, with every hash checked back to Base.
- Wrote the contract, the engine tests (the court reproduces the auditor's numbers on all four real results) and the
  contract and consensus tests.

### First live runs and what they taught (17:00 to 18:10)

- The clear case (37 of 100) was upheld by code and the token-count case dismissed, from the first run on.
- The borderline case exposed how much AI jurors disagree. The first leader struck 13 of 24 questions, above the then
  50% cap. Later runs on successive versions of the rules ruled it OVERTURNED three times (17, 16 and 9 questions
  struck), INCONCLUSIVE once (1 question struck), and once reached no agreement at all.
- Jury probe (`examples/jury-j1.json`, `jury-j2.json`): the court's exact question sheet sent to 18 Studio validators,
  which ran 9 distinct models (one model gave 6 of the 18 readings). 4 gave no usable answer; of 14 usable, 2 struck
  nothing, 7 struck only the bismuth question and 5 struck 7 to 17. Every reading that struck anything struck bismuth.
- Fixes along the way: the strike cap raised to three quarters; a parser that ignores a broken entry but needs valid
  entries for half the questions (one model answered `{}`, another ended its list with an empty object); the prompt sent
  as plain text (a model answered a JSON list and the runtime's JSON mode crashed the transaction); publication.json
  must parse as an AntSeed publication (gateways sent error pages with status 200); a fourth gateway (filebase) after
  Pinata, w3s.link and nftstorage.link rate-limited Studio.
- Privacy: the test evidence was replaced with redacted, re-anchored copies (seller ids masked, network addresses
  removed; `tests/fixtures/MANIFEST.json` keeps the original hashes); the evidence mirror was removed; a test now scans
  every committed file for peer ids and IP addresses.

### First independent audit and fixes (18:40 to 19:15)

An independent audit rated the build not ready (2 critical, 5 high, 8 medium, 10 low findings). Fixed:

- **Free split (critical).** A case citing a Base transaction that does not exist used to end in a 50/50 split after
  the window. Now every case is verified first (the evidence and eligibility, by code, with strict agreement and no AI);
  a case that is never verified, or cites a missing transaction, is dismissed and the filer's bond goes to the other
  side. The bond is at least 10% of the price.
- **One juror forcing a split (high).** A validator now accepts a leader's split only if its own reading is a split
  too, or it struck every question the leader struck itself.
- **Unreadable calibration answers (high).** Counted as AntSeed does (left out), with tests that derive the counts from
  the raw evidence of all four real results.
- **Window burning (high).** After a seller's case is dismissed the buyer has at least another hour to file.
- **Live claims (high).** Every case re-run on the final contract (below); the page and README now cite only it.
- **Internet Court fit (high).** Deal terms in the Internet Court "Adjudicated" shape, an `internet_court_summary`
  view in the decision format of its GenLayer review interface, a `bundle` command that prints a case as that
  interface's review input, and SKILL.md rewritten as a connector skill. No third-party logos are used (GenLayer, AntSeed, Internet Court): names in plain text only.
- Medium: two Base RPCs must agree on the receipt; no "any epoch"; the contract stores a fingerprint of the seller's id,
  never the id; fetch failures extend the window a bounded number of times and `expire` records the real reason; the
  CLI has every step and a key-file option; overclaims and jargon corrected; 36 of 36 mutants caught (four survivors
  from the audit now have tests).
- Low: the fixture note moved out of LICENSE; machine paths removed from tools; the CLI check runs the contract's own
  evidence code; offline instructions in README; CI actions pinned by commit and the GenVM download checked by SHA-256;
  page layout fixed for phones.

### Live on that day's contract (19:05 to 19:13)

Contract `0x68ea5832eCcf437C1Da5fc02e76B5cbA6cac2D73` on GenLayer Studio (deploy tx
`0xdf9d1bec77709160d1be1a91dfbbc258052a38df94186d33b27d115de8dd9e46`), code SHA-256
`b3083f80dd11c34edd45e74b16d3cd99e1d55eb5af97cf597a75eb4557477a5f` (`contracts/wrong_model_court.py`). Record:
`examples/live-f1.json`.

| case | result | transaction |
|---|---|---|
| Borderline DIFF (24 of 120), buyer filed | verified `0x85130feabe5246b4fd16cf9d6eb82ee3f68b4aaf374360329b69407af9d1a5c9`; then **OVERTURNED** in the first round: the leader (claude-sonnet-5.5) struck 16 of 24 (rerun 8 of 104, p 0.951); validators running deepseek-v4.1-flash and gpt-oss-120b reached OVERTURNED themselves, two were idle. Seller paid 5 GEN plus the buyer's 1 GEN bond. | `0xe339c23197a0f1965e1d7d961c0817f157430d86927b547804060af07eccc2b4` |
| Clear DIFF (37 of 100), seller filed | **UPHELD by code** at verification (leader gpt-oss-120b; grok-4.3 and gpt-6.1-sol agreed). Buyer refunded and paid the seller's bond. | `0x0a051880627fba5c736e1f2e3c3aa6f1e333103292203f2dd2b511d699817eca` |
| Token-check DIFF, buyer filed | **Dismissed** (NE_NOT_QUESTIONS); bond to the seller. | `0xe7c5704ee12bbfdcb4e6705b3921eaa5ffdd7380e9395b94f9c831cc4c66be54` |
| Attack: seller files citing a Base tx that does not exist | **Dismissed** at verification (NE_RECEIPT: two RPCs report no such transaction; leader gpt-6.1-sol, three validators agreed); bond to the buyer. | `0xbaa7495fc556583023af928d10213f17bae52d61e488a67aa85553a63ea1a302` |
| ...then the buyer files the real clear audit | **UPHELD by code**; the buyer withdrew 7 GEN (price, the seller's bond, its own bond). | `0xe790b9b7763acaafa4aaed6c05b593eb294097d1fea191ac92fb7d560dd7346e` |

The Internet Court view of the borderline case reads `continue` (seller paid) and of the attack deal `revoke` (buyer
refunded). The borderline ruling is one draw: earlier versions of the rules gave other answers for the same evidence
(above), and the outcome can still depend on which validators are drawn.

## Where things stood (19:15)

- 381 direct-mode tests pass; 36 of 36 mutants caught.
- Not done: Bradbury testnet; GitHub Pages not enabled; a live "read a case" panel on the page (the page shows the
  recorded results and links each transaction).
- The repository was then re-created and published as one clean commit.

## Monday 7 December 2026

### Second independent audit and fixes (05:50 to 06:40)

A second independent audit rated the build "ready after fixes": both critical findings and four of five high findings
fixed, five partly fixed, and new findings (1 high, 5 medium, 5 low). Fixed:

- **Three fake cases (high).** The 3-case limit counted both sides' cases, so a seller could file three cases citing
  a transaction that does not exist, have each dismissed in minutes, and then be paid in full because the buyer could
  no longer file. Now each side has its own three filings: the seller's cases never use up the buyer's. The attack is
  a test (and was run live, below).
- **A cautious lead juror (medium).** A validator used to accept a leader's split if it had struck every question the
  leader struck. A leader that struck only the bismuth question could therefore turn a seller's win into a split,
  because every overturning reading strikes bismuth too. Now a split, like every outcome, needs validators whose own
  reading reaches it.
- **Outages (medium).** A case stopped only by RPC or gateway outages used to be dismissed with the filer's bond lost
  (and a buyer near its deadline could lose the refund). Now, if every recorded attempt in a window failed to fetch
  the evidence, the case is adjourned: bond back, the deal reopens, the buyer gets an hour to file again. If one
  gateway serves a wrong publication.json, the other gateways' copies are tried. All four Base RPCs are asked, and
  "no such transaction" needs two saying so with none returning the receipt, so RPC order no longer decides it.
- **AntSeed's recorded verdict (partly fixed before).** The court now reads, from the same Base receipt, the audit
  contract's per-seller report and requires that AntSeed recorded the DIFF with this transaction (2 of 2 auditor
  reports for all three real audits). The test copies keep those logs, with agent ids replaced by stand-ins.
- **The README's offline command** used a 42-character seller id and printed NOT ELIGIBLE. Fixed; the command line now
  refuses a seller id that is not 40 hex characters, and a test runs the README command as printed.
- **Old Studio records (medium).** Early test-network runs (fetch probes, the evidence mirror, contract versions
  before the seller fingerprint) stored copies of the public evidence on Studio, including full seller ids and one
  node IP address. Those records cannot be deleted. In `examples/`, their transaction hashes and addresses are now
  replaced by SHA-256 commitments (`tools/redact_examples.py`), so the repository no longer points to them. A scan of
  every Studio transaction the repository still references (131, including today's runs) finds no full seller id
  and no IP address. The first
  public commit still contains those references: the history is not rewritten.
- **Tests that pin the rules (medium).** New tests for every surviving mutant from the audit; mutation testing now has
  70 mutants (35 kept from the first round, 35 new), all caught.
- Internet Court fit: one mandate id for the decision view and the review input; the review input now has every field
  the Internet Court skill lists (review window, costs, prior decisions); dismissed and adjourned cases score 50 (no
  ruling on the merits); "pending" and "escalate after the split was executed" are documented as adaptations. The web
  page has a "read a case live" box that reads any case from Studio in the browser.
- Low: the page's fine print shows the real on-chain evidence hash (the test copy's re-anchored hash beside it); the
  page's rerun handles unreadable calibration answers as the contract does; stale text fixed; times in this log are
  now UTC.

### A first run of the fixed rules (06:20 to 06:36)

Contract `0x7Adc7ba1A7634825e8fec32F43dB703B102Adea8` (record: `examples/live-f2.json`). Every case behaved as intended:
the clear case upheld by code, the token-check case dismissed, both attacks dismissed and the buyer refunded, a fourth
seller filing refused. The borderline case was a **split**: the leader (gpt-6.1-sol) struck only the bismuth question,
and two validators (gpt-6.1-sol again, and gemini-3.5-flash-lite) reached a split with their own reading, while
minimax-m3 and gpt-oss-120b did not. Under the new rule that is a legitimate split (the others reached it themselves),
and it shows again that the draw of validators matters. The ruling record still carried a sentence from the old rule
("or endorsed every strike of a split"), so the contract was corrected and redeployed, and every case was run again.

### Live on the morning's last contract (06:38 to 06:59; replaced after the third audit)

Contract `0x56382Df9A84C36E3efB302bc4D0bb6d009B9A5ff` on GenLayer Studio (deploy tx
`0xe5c7baa8ddaa8d50a4a1d9260647a78b9f9a419a2d5d7811f1f252c32b8202de`), code SHA-256
`3f7c17207965d55fb6a19dbf91c3f4f6d9947e19f052122af3402e4aa5abddac` (`contracts/wrong_model_court.py`). Record:
`examples/live-f3.json`. Price 5 test GEN, deposit 1 test GEN on every deal. Model names are each validator's main
model as Studio reports it; Studio lets a validator fall back to another model.

| case | result | transaction |
|---|---|---|
| Borderline DIFF (24 of 120), buyer filed | verified `0x2b9319659b4b3efd8849a662532a77312b0875cca653ebe1fcc6213db6bbefcc` (AntSeed recorded the DIFF: 2 of 2 reports). Hearings 1 and 2 ended UNDETERMINED (no agreement after four rounds each; the last leaders, claude-sonnet-5.5 with 17 strikes and gpt-oss-120b with 10, both proposed OVERTURNED but were not joined by enough validators), which changed nothing: `0x5ecf1171eca5079ad9ca593b8bb4f3eefa27ef921353b15e0fcc07bcf31b6d32`, `0xd551088c2a7356799698d206912b316bed07c5ebcda6d5259770d4a01759deb6`. Hearing 3: **OVERTURNED** in the first round: the leader (deepseek-v4.1-flash) struck 8 of 24 (rerun 16 of 112, p 0.340); two validators reached OVERTURNED on their own reading (Studio lists their main models as kimi-k2.7-code and claude-sonnet-5.5, but its usage record shows both answers came from claude-sonnet-5.5, one through Studio's fallback after the kimi model timed out; corrected after the third audit), gemini-3.5-flash-lite and gpt-6.1-sol did not. Seller paid 5 GEN plus the buyer's 1 GEN deposit. | `0x4f1d2a8b7b34ece1adfdc48dce1bade082cc0a44b3c47149e15dd5c40e07e565` |
| Clear DIFF (37 of 100), seller filed | **UPHELD by code** at verification (leader minimax-m3; claude-sonnet-5.5 and qwen3.8-27b agreed). Buyer refunded and paid the seller's deposit. | `0x125ac79bc65e03286d9f3535a3b60d454047936f1d6c7418fb09fbf4af3ed14d` |
| Token-check DIFF, buyer filed | **Dismissed** (NE_NOT_QUESTIONS); deposit to the seller; the deal reopened. | `0x203d2b1c76122b9e9f7620f422d6069d57122320f492741cbc5cb85c4fa8b5ce` |
| Attack: seller files citing a Base tx that does not exist | **Dismissed** at verification (NE_RECEIPT: two RPCs report no such transaction, none returned it); deposit to the buyer. | `0xbeef8676d12c3d2d120f78a9db7c5f57d4fe26348fa0ba042379a0fc794fbb77` |
| ...then the buyer files the real clear audit | **UPHELD by code**; the buyer withdrew 7 GEN. | `0xbd5d7d572e4603fbe5bd7a17498ca48ff0b8934dbe5fe295464c71bbfbe7e451` |
| Attack: the seller files three such cases to use up the case limit | Each **dismissed** (NE_RECEIPT; the first led by gpt-6.1-sol with grok-4.3, glm-5.3 and gpt-6.1-sol agreeing): `0x1791b23db427b74721fcdc3a142dedade671ee20fe06cdcb65369b847c7ec5b4`, `0x4b2ed680391356ac3b10d473a1838a268e2c5b77e16fa3bda9d065f2f154195f`, `0x6713c0d34e2c037399efe5efe6aef387995e398159f4bd9ef7aacf04cebae78d`. A fourth seller filing was **refused** ("the seller has filed its maximum number of cases for this deal"): `0xf23223b7714effb879e7826aac2c3f7efdd8ccf7b2b6bf50dc212ae0e7d466d4`. | |
| ...then the buyer files the real clear audit | **UPHELD by code**; the buyer withdrew 9 GEN (the payment, three seller deposits, its own deposit). | `0x4e0e515c18047f0ef8af532de1145af9ee85cb4ada18c0586bac6e5cc9b2cf52` |

The Internet Court view reads `continue` (score 100) for the borderline case, `revoke` (score 0) for the clear case
and both attack deals, and `continue` (score 50) for the dismissed token-check case. The deciding borderline reading
struck 8 questions: 5 of the 11 we think are contested (tests/fixtures/SOURCES.md) and 3 we would keep, including the
Jack Ryan question (the expected answer, five actors, is right); on our 5 alone the outcome is the same. The
token-check deal reopened after the dismissal, so its 5 GEN stays in escrow until its release time.

## Where things stood (07:10)

- 427 direct-mode tests passed; 70 of 70 mutants caught.
- The web page was ready for GitHub Pages from `docs/`. (Pages was switched on later that day:
  https://brilliantnodes.github.io/wrong-model-court/.)
- Not done: Bradbury testnet.

### Third independent audit and fixes (20:00 to 21:20)

A third, final independent audit rated the build "ready after fixes": no critical or high findings, three medium and
eight low. Fixed:

- **A fake case dressed up as an outage (medium, M1).** A filer could cite a real Base transaction whose record is too
  large for any blockchain gateway answer (over 4 MB: about 12,500 empty events, under a dollar of gas). Every records
  check then failed as "could not fetch", and the case was set aside with the deposit returned instead of thrown out.
  Three such filings let a buyer hold the seller's payment for 717 minutes at no cost, and a seller could time the
  buyer's last hour the same way. Now:
  - the court first asks every gateway for the cited transaction itself (always small) and requires two to agree that
    it was sent to AntSeed's audit contract; anything else is "not an AntSeed audit": thrown out, deposit lost, and the
    large record is never fetched;
  - the audit's week (epoch) and model are read from the blockchain event and compared with the deal before any file
    is fetched, so a real audit of another week or model whose files are gone is thrown out, not taken for an outage;
  - a case can be set aside only before its records are checked, and only once per side per deal; a second such case
    from the same side is thrown out. With a genuine outage the buyer's worst delay is now 418 minutes, 239 of them
    free (the auditor's scenario, replayed in `tests/direct/test_audit3.py`);
  - after a set-aside or a dismissed seller case, the next hour is the buyer's alone: the seller cannot refile into it.
- **"Two validators running two other AIs" (medium, M2).** Studio's usage record for the deciding hearing on the
  previous contract shows both agreeing answers came from claude-sonnet-5.5, one through Studio's fallback. Corrected
  above and in the README; the README now says where a fallback shows in Studio's record.
- **Mutants that survived (medium, M3).** The auditor's four kill tests are in, plus a test and a mutant for every new
  rule. One old mutant became equivalent (only unverified cases can be set aside now, and their failed attempts are
  always fetch failures) and was removed. Result: 91 of 91 mutants caught; 453 tests pass.
- Low: the live page address is at the top of the README and on the page; the README's outage claim now says exactly
  what an outage can and cannot do (an AI-model outage for a whole hearing window ends in the split; verified cases are
  never set aside); a fifth blockchain gateway was added, because publicnode answers "403" rather than "no such record"
  for records it does not know and 1rpc sometimes answers "410"; `tools/redact_examples.py` now says plainly that its
  commitments are unsalted (they remove links, they do not stop matching by hashing Studio's public list), and that the
  first public commit a2e7c88 still holds the original references; the page's question column stays readable at
  390 px; the live box says "there is no case N" for a case that does not exist; the decision text uses plain words,
  not codes; sellers appear as Seller A and Seller B, with their short ids in fine print; the token-check escrows left
  open on the earlier contracts are being released (below).
- The GitHub repository description and homepage could not be changed from this workspace (the proxy refuses
  repository settings writes). Text for the owner: description "An appeal court for AI model audits, built by
  Brilliant Nodes on GenLayer. Independent demo, not endorsed by AntSeed, Internet Court or GenLayer."; homepage
  https://brilliantnodes.github.io/wrong-model-court/.

### Live on the final contract (20:41 to 22:46)

Contract `0x489D389c18eeD0D7f8095A8C60b0103e552830d0` on GenLayer Studio (deploy tx
`0x0c6e9b25552da9fa89c2cc9acf21104e87880e7046d8edf0c7fa431b88bf2216`, FINALIZED), code SHA-256
`a0968e9c0347f504b3ac35fb31d46acbc577da3c0c2297817c06bf792b463d7a`: Studio's deploy record holds exactly the bytes of
`contracts/wrong_model_court.py`. Record: `examples/live-f4.json` (the runner, `tools/live.py`, can now resume after an
interruption). Price 5 test GEN, deposit 1 test GEN on every deal.

| case | result | transaction |
|---|---|---|
| Borderline DIFF (24 of 120, Seller A), buyer filed | verified `0xfcc0239a5fccf136396d8e92dd59b0141ebfa2b8938d4f75daad0b0fc772cc2b`. First hearing: **INCONCLUSIVE, the escrow split** (2.5 GEN each, the buyer's deposit back). The leader struck only the bismuth question (UNIT_OR_FORMAT; rerun 23 of 119, p 0.0327, one question from the line). Two validators reached INCONCLUSIVE on their own reading and two were idle. Studio's usage record names the leader's model policy gemma-4-31b-it and the two agreeing validators' policies gemini-3.5-flash-lite and gpt-6.1-sol; those two report identical token counts (2,901 in, 510 out), so Studio's routing may have served both from the same model. | `0x55110fbdb007883df66891bec28914b251121aa21d2218e679e8b7fd821c3471` |
| Clear DIFF (37 of 100, Seller B), seller filed | **UPHELD by code** at verification. Buyer refunded and paid the seller's deposit (withdrew 6 GEN). | `0x3e20655ebc3f30bd37bbff91f274dace9c7dfec871a6f61b5c4df04ffeda4084` |
| Token-check DIFF (Seller A), buyer filed | **Dismissed** (NE_NOT_QUESTIONS); deposit to the seller; the deal reopened and was released to the seller after its 60 minutes (`0xad7a0a38ae727ff692dd97c028004f0f8d14c1438cc1654339573feb412b6a38`); the seller withdrew 6 GEN. | `0xee496a9a91dc3df34d5fdfd1a76ea46cc3aa2364700c6e78e6e8bc9595d990f8` |
| Attack: seller cites a Base tx that does not exist | **Dismissed** (NE_RECEIPT: "3 RPCs report no such transaction on Base, none returned it"); deposit to the buyer. | `0x7c6fc3aa3a642c147e12b7b21cf2b1de91e6b6ba0d833bdedbe854da5da04038` |
| ...then the buyer files the real clear audit | **UPHELD by code**; the buyer withdrew 7 GEN. | `0xf75390647347ad3077f38c2722d29110cb0dc8da81050ccf7c9197116e230448` |
| Attack: the seller files three such cases to use up the case limit | Each **dismissed** (NE_RECEIPT): `0xf2adc98316af67a0e0f290c5b7808108c56a81ac46c8ccb95d505c1dd23d320e` (20:43), `0x7e1e19198e50543c8ac0165b6d9e99e5e2438a8a7465aa3ba5e10e0ecfc33047` (21:43), `0x6b7c6f1a7a3c980e571dc06e8bf1257704ffcf78a48f3c0bd2a0ced838656e3f` (22:44). A seller refiling straight after the first dismissal was **refused** ("this hour is the buyer's to file in"): `0xaa289a1aa7cfe39f52f7edb668d3518167f9adbeecc6e99505f475444ec39756`. A fourth seller filing was **refused** ("the seller has filed its maximum number of cases for this deal"): `0x4c6115cea2fcb55123ce6484ba6af705aaae1a57fc8cf9c8a9712af76266cf28`. | |
| ...then the buyer files the real clear audit | **UPHELD by code**; the buyer withdrew 9 GEN (the payment, three seller deposits, its own deposit). | `0xe814b32e1549ba224be2e00cec32478db83b9e44d8fe2be4dac493b6142fa593` |
| **M1 attack:** the buyer cites a real Base transaction (block 67,385,000; 266 events, a 178 KB receipt) that was not sent to AntSeed's audit contract | **Dismissed at the first check** (NE_NOT_AUDIT_TX: "the transaction was sent to 0xf39fdf817e..., not to AntSeed's audit contract: it is not an AntSeed audit"); the receipt was never fetched; the buyer's deposit went to the seller (the seller withdrew 1 GEN). | `0xace7e41328fb52063a847d8bcf9542f041164085ccfd6d7f12a3e591fbb5fb15` |
| ...then the buyer files the real clear audit | **UPHELD by code**; the buyer withdrew 6 GEN (the payment and its own second deposit). | `0xf7df8451715d90a340a6025f4258f5156f5bdbf79a49d363e1649564b2a4f600` |

The live M1 transaction is a real one we found by scanning Base blocks for the receipts with the most events; it is not
over 4 MB (we found none that large, and did not create one). The court dismissed it from the transaction's header
alone, before any receipt was read, so its size made no difference; the over-4 MB case is covered by
`tests/direct/test_audit3.py`.

The Internet Court view reads `escalate` (score 50, the split already executed) for the borderline case, `revoke`
(score 0) for the clear case and the three attack deals, and `continue` (score 50) for the dismissed token-check case.
After the run the contract's totals read: 6 deals, 11 cases, 41 test GEN paid in and 41 withdrawn, 0 held, 0
credited.

### Earlier escrows released

The token-check deals on the three previous contracts each still held 5 test GEN after the deal reopened. Each is
released to its seller once its release time passes, and the seller withdraws: f1 (`0x68ea5832…`) released
`0x93ea900e6b1b62462bba029688d7a6f47d156c9aa0728c53f4766caf356bf068`, withdrawn
`0x67007ba5a235c74738d87eb83dead076419b69d0874c4edf38ead4a7d8a36463` (that contract now holds 0). f2 (`0x7Adc7ba1…`,
deal 3) released `0x78f2e8c06d5929d0f6708feddc2aa6f917754d986c12504c079162baeb3954e6`, withdrawn
`0x3bd52362bd3d250d222ef3235f8073111e825ea4ed5e3249feec23859fee0756` (holds 0). f3 (`0x56382Df9…`, deal 2) was
released after its release time (8 Dec 06:38 UTC) and its 5 test GEN withdrawn
`0x1481f8e79f2107e4b5d439c724282c764b01aedb346e797511495b64eafc4ab9` (holds 0). No escrow on any of the four
contracts holds test GEN any more.

## Tuesday 8 December 2026

### Fourth independent audit: READY, 8 optional Low items

An independent final check found no Critical, High or Medium items. The contract was not changed or redeployed.

- **L1, five surviving mutants.** The auditor's five kill tests are in `tests/direct/test_audit4.py` (the buyer's full
  hour after a seller dismissal and after an adjournment, real-size transaction answers, non-200 answers at the
  transaction check, a checksummed destination), and the five mutants are in `tools/mutate.py`. Result: 458 tests
  pass; 96 of 96 mutants caught.
- **L2.** README, SKILL.md and the page now say plainly: once the records are checked, someone must call the hearing
  within the hour, or the money splits; anyone can call it, so buyers should watch their deals.
- **L3.** README: two colluding gateways could also block a real case, which can cost a second filing's deposit.
- **L4.** README and DESIGN now agree with the live record: four RPCs normally answer "no such transaction", and three
  did from Studio in every live check.
- **L5.** The page says earlier contract versions overturned the same borderline case; its live table shows plain
  words, with the codes in fine print; the "Expected" header no longer wraps at 390 px.
- **L6.** The f2 and f3 escrows are released and withdrawn (above).
- **L7.** The GitHub description and homepage still need the owner (text above).
- **L8.** DESIGN section 10 notes the wording nit in the decision text for a case upheld by code.

## Where things stand (8 Dec)

- 458 direct-mode tests pass; 96 of 96 mutants caught (`examples/mutation-result.txt`).
- Live page: https://brilliantnodes.github.io/wrong-model-court/ (GitHub Pages from `docs/`), with a "read a case live"
  box that reads any case on the final contract from Studio in the browser.
- Not done: Bradbury testnet.
