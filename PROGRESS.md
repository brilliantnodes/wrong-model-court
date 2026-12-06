# Progress (Dubai time, UTC+4)

A public log of how the build went, including what did not work. Full records of every live transaction are in
`examples/` (redacted: no seller peer ids).

## Sunday 6 December 2026

### Building and first evidence (19:52 to 21:00)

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

### First live runs and what they taught (21:00 to 22:10)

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

### Independent audit and fixes (22:40 to 23:15)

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

### Live on the final contract (23:05 to 23:13)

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

## Where things stand (23:15)

- 381 direct-mode tests pass; 36 of 36 mutants caught.
- Not done: Bradbury testnet; GitHub Pages not enabled; a live "read a case" panel on the page (the page shows the
  recorded results and links each transaction).
- Not published yet: this history will be pushed as one clean commit once the public repository has been re-created.
