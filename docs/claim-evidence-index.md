# Claim-evidence index

Every substantive claim in this pack, its label, and where the evidence
lives. Primary source citations are pinned to commit
`0085a1ff885d6a446369cf73a4430f75af22be55`.

Labels: **MEASURED** (executed on the reference build),
**SIMULATED** (model, no live execution), **UNTESTABLE** (no control
exists / cannot be executed in this lab).

## Inventory claims (MEASURED — from the vendored sources)

| # | Claim | Evidence |
| --- | --- | --- |
| C-01 | 107 amendments registered: 41 features, 50 fixes, 16 retired; 64 DefaultYes, 23 DefaultNo, 4 Obsolete | `outputs/inventory_check.json` (census), `evidence/pinned-sources/include/xrpl/protocol/detail/features.macro` |
| C-02 | PostFiat-specific amendments `PF_AccountExclusion` and `PF_ValidatorVoteTracking` are both `Supported::yes, DefaultNo` | `outputs/inventory_check.json` (postfiat_entries), `features.macro:45-46` |
| C-03 | Post-fix threshold is 67/100, strictly greater; pre-fix 204/256, `>=` | `outputs/inventory_check.json` (threshold_checks), `SystemParameters.h:83-85`, `AmendmentTable.cpp:326-376` |
| C-04 | Default majority hold is 2 weeks; minimum 15 minutes via `[amendment_majority_time]` | `SystemParameters.h:88`, `Config.cpp:872-899`, `Config.h:248` |
| C-05 | Flag ledgers every 256 ledgers | `Ledger.h:426`, `Ledger.cpp:970-977` |
| C-06 | `AmendmentState.enabled` is one-way; no `disable()` exists on the interface | `outputs/inventory_check.json` (one_way_enable_comment, amendment_table_has_disable=false), `AmendmentTable.cpp:292-306`, `AmendmentTable.h:57-139` |
| C-07 | No `emergency` in vendored code; the only `halt` is the unrelated `OrderBookDB.cpp:110` use | `outputs/inventory_check.json` (emergency_hits_in_code=[], halt_hits_in_code), `OrderBookDB.cpp:110` |
| C-08 | `feature` RPC lists/vetoes/un-vetoes per node; admin role required to change a vote | `Feature1.cpp:47,78-86`, `Handler.cpp:111` |
| C-09 | Config `[amendments]` / `[veto_amendments]` ignored once `FeatureVotes` exists in `wallet.db` | `AmendmentTable.cpp:587-627`, `Wallet.cpp:298-313`, `Wallet.h:150` |
| C-10 | `stop` RPC stops one local process only, sends no signal to peers | `Stop.cpp:33-37`, `Handler.cpp:173`, `Application.cpp:1709-1720` |
| C-11 | `ledger_accept` closes a ledger immediately, standalone only | `LedgerAccept.cpp:35-50`, `Handler.cpp:120-124` |
| C-12 | Amendment-blocked: node drops to `CONNECTED` and stops validating when a validated ledger enables an unsupported amendment | `LedgerMaster.cpp:311-317`, `NetworkOPs.cpp:1830-1845`, `RCLConsensus.cpp:1025-1030` |
| C-13 | `server_info` surfaces `amendment_blocked` and unsupported-majority warnings with `expected_date` | `NetworkOPs.cpp:2647-2673,2811-2812`, `AmendmentTable.cpp:806-811,988` |
| C-14 | Fresh genesis enables all supported non-vetoed amendments | `Application.cpp:1769-1776`, `AmendmentTable.cpp:840-845` |
| C-15 | Trusted votes retained 24 h after last sighting | `AmendmentTable.cpp:172-174` |
| C-16 | `PF_ValidatorVoteTracking` gates vote tracking: `doVoting` returns early while disabled; otherwise one `ttVALIDATOR_VOTE` pseudo-transaction per trusted validator per ledger is generated; votes recorded only for trusted validations. Whether a generated pseudo-transaction lands in a ledger depends on the network ID (preflight rejects it on networks with ID ≤ 1024 — finding F-13) | `ValidatorVoteTracker.cpp:50-54,75-127,160-162`, `RCLValidations.cpp:197-216`, `Change.cpp:552-...`, `Transactor.cpp:56-68` |
| C-17 | A user cannot submit a `ValidatorVote` transaction: `Change` pseudo-transactions require account zero, fee zero, sequence zero, no signature | `Change.cpp:53-94` |

## Model claims (SIMULATED)

| # | Claim | Evidence |
| --- | --- | --- |
| M-01 | Veto inside the hold window clears the majority; the amendment never enables | `outputs/amendment_scenarios.json` scenario S1 |
| M-02 | Veto after hold expiry changes nothing; the amendment enables at the first flag ledger after the hold | `outputs/amendment_scenarios.json` scenario S2 (negative control) |
| M-03 | Oscillating support gains and loses the majority without ever completing the hold | `outputs/amendment_scenarios.json` scenario S3 |
| M-04 | A superseding amendment enables through the full 67%/hold path; the bad amendment stays enabled throughout | `outputs/amendment_scenarios.json` scenario S4 |
| M-05 | After enable, veto, config veto + restart, and stop + restart all leave the amendment enabled | `outputs/amendment_scenarios.json` scenario S5 |
| M-06 | Threshold boundaries: 7-of-10 passes under 67% (would fail under 80%); 2-of-3 fails under strictly-greater; 204-of-256 passes pre-fix | `outputs/amendment_scenarios.json` scenario S6 |

## Live drill claims (MEASURED — filled in from the drill records)

| # | Claim | Evidence |
| --- | --- | --- |
| D-01 | D1 run 1: veto inside the hold cleared the majority; amendment never enabled | `drills/d1-run1/record.json` |
| D-02 | D1 run 2: veto after hold expiry did not prevent enablement | `drills/d1-run2/record.json` |
| D-03 | D1 run 2: on network 0, `ValidatorVote` pseudo-transactions did NOT appear in ledgers after activation (0 in each of 514–516 — generated, then rejected at preflight, finding F-13) | `drills/d1-run2/record.json` |
| D-04 | D2: three independent stops froze the network; no coordinated halt message exists | `drills/d2-run1/record.json`, `drills/d2-run2/record.json` |
| D-05 | D3 (re-runs with `--load`): restart resumes the chain — all three nodes immediately reported the frozen ledger (same hash); first new ledger 21 (run 1) / 9 (run 2); three-way agreement | `drills/d3-run1/record.json`, `drills/d3-run2/record.json` |
| D-06 | D4 run 1: every disable lever failed; amendment stayed enabled | `drills/d4-run1/record.json` |
| D-07 | D4 run 2 path (a): pre-activation veto prevents the bad state | `drills/d1-run1/record.json` (same procedure) |
| D-08 | Unit suites against the reference build: `Feature` passes (3,797 tests, 0 failures); `AmendmentTable` fails 64 of 1,179 tests (stale 80% threshold expectations — finding F-14) | `drills/unit-suites/record.json` |
| D-09 | D1 run 2 on network 2025: `ValidatorVote` pseudo-transactions DO appear after activation — exactly one per ledger (514–516) | `drills/d1-run2-net2025/record.json` |

## UNTESTABLE claims (never inferred)

| # | Claim | Why it cannot be executed here |
| --- | --- | --- |
| U-01 | A network-wide halt as a single coordinated action | No such primitive exists (finding F-03); D2 records three independent stops instead |
| U-02 | Disabling an enabled amendment on a live network | No such control exists (finding F-01); D4 records the absence |
| U-03 | A real multi-validator 67% majority at mainnet scale | Topology B has three local validators under one operator |
| U-04 | The 2-week production hold behaviour | Lab compresses the hold to its 15-minute floor; 2-week behaviour is extrapolated from the same code path |
| U-05 | Amendment-blocked node recovery by upgrade, executed live | Needs a second build variant without support for the same amendment; documented procedure + unit suites only (D4 path b) |
| U-06 | Recovery by superseding amendment, executed live | No in-tree amendment pair demonstrates a supersede; design only, modelled in S4 |
| U-07 | The §5.1 emergency-stop patch, implemented and drilled | Design only (`docs/patch-design.md`); not compiled or tested in this pack |
