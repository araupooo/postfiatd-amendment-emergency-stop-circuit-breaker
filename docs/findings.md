# Findings register

Severity-ranked findings about what can stop or reverse a bad amendment
in postfiatd at pinned commit
`0085a1ff885d6a446369cf73a4430f75af22be55`. All file:line citations are
from that tree; the vendored copies are in `evidence/pinned-sources/`.

Summary: 14 findings — 2 Critical, 4 High, 5 Medium, 2 Low,
1 Informational. F-13 and F-14 were added by the live drills.

## F-01 — Critical — No amendment disable: `enabled` is a one-way switch

An amendment that has been enabled cannot be disabled by any control
in the tree. `AmendmentState.enabled` is documented in code as
one-way: "once an amendment is enabled it can never be disabled, but
it can be superseded by a subsequent amendment"
(`src/xrpld/app/misc/detail/AmendmentTable.cpp:292-306`). The
`AmendmentTable` interface (`src/xrpld/app/misc/AmendmentTable.h:57-139`)
has `veto`, `unVeto` and `enable` but no `disable`. No RPC, config
option, or code path clears `enabled`, and no in-tree amendment pair
demonstrates a supersede.

Live evidence: drill D4 run 1 — disable attempted by every available
lever (`feature` veto, config veto + restart, stop + restart); the
amendment stayed enabled through all of them. See
`drills/d4-run1/record.json`. Model evidence: scenario S5
(`outputs/amendment_scenarios.json`).

Impact: a bad amendment that reaches activation is permanent in the
ledger's rule set. Recovery is only a superseding amendment (new code,
new vote, same 67% / hold path) or an operator upgrade for an
unsupported amendment on an outdated node.

## F-02 — Critical — No live amendment emergency stop; veto is the only lever, time-boxed to the hold window

There is no RPC, config option, or consensus message that halts or
rolls back an in-flight activation. The only intervention is the
veto (`feature` RPC, `Feature1.cpp:47,78-86`; `AmendmentTable::veto`,
`AmendmentTable.cpp:736-760`), which only changes future votes: if a
majority is already recorded in the ledger `Amendments` object, the
amendment still activates when the hold expires unless validator
support drops below threshold first (`tfLostMajority`,
`src/xrpld/app/tx/detail/Change.cpp:309,325-338`). A veto issued after
the hold has expired is too late — the enabling pseudo-transaction is
already scheduled at the next flag ledger.

Live evidence: drill D1 run 1 (veto inside the hold: majority
cleared, never enabled) vs run 2 (veto after hold expiry: amendment
enabled anyway). See `drills/d1-run1/record.json` and
`drills/d1-run2/record.json`. Model evidence: scenarios S1 and S2.

Impact: the emergency window is exactly the majority hold (default
2 weeks, floor 15 minutes via `[amendment_majority_time]`). An
operator who notices a bad amendment late has no faster lever than
dropping support below threshold before the hold expires. See the
patch design (`docs/patch-design.md`) for the proposed stop control.

## F-03 — High — No network-wide halt signal

A case-insensitive search for `halt` across `src/xrpld` returns only
one unrelated use (`src/xrpld/app/ledger/OrderBookDB.cpp:110`,
"Update halted because the process is stopping"). There is no
broadcast halt command, no halt pseudo-transaction, and no
coordinated-stop RPC. Halting a network means stopping each
validator's process individually (`stop` RPC, `Stop.cpp:33-37`,
admin only, stops one node and sends no signal to peers) and hoping
operators act. There is no in-protocol way to freeze ledger
production at a chosen sequence.

Live evidence: drill D2 — the freeze is three independent stops 10 s
apart; no coordinated halt message exists in any log. See
`drills/d2-run1/record.json` and `drills/d2-run2/record.json`.

Impact: "halt the network" is operator procedure, not a protocol
primitive. The freeze point depends on when the stops are issued, and
cannot be chosen as a ledger sequence in advance.

## F-04 — High — No safe-restart-after-halt procedure in code

Restart is ordinary startup (load/replay from the local DB, rejoin
consensus). Nothing in the tree coordinates a multi-validator
restart, orders validators back online, or verifies a common restart
ledger. A halted network resumes only when enough validators restart
and reach consensus again; divergent local states after an
uncoordinated halt are resolved by normal consensus, not by any
halt-specific recovery path.

Live evidence: drill D3 — restart is ordinary startup; consensus
resumes without manual intervention once quorum is back. Re-runs
with `--load` prove a true resume: frozen at ledger 5, all three
nodes immediately reported the frozen ledger (same hash) on
restart; first new validated ledger 21 (run 1, 85.1 s) and 9
(run 2, 40.1 s); three-way agreement both runs. See
`drills/d3-run1/record.json` and `drills/d3-run2/record.json`.
(Note: plain restarts without `--load` start a fresh genesis chain
— `START_UP` defaults to `NORMAL` — so the first D3 runs, which
restarted without it, measured fresh chains, not resumes; they
were re-run with `--load` and only the re-runs are in this pack.)

Impact: after a halt, recovery time is dominated by DB load and peer
reconnection, and reconvergence is emergent rather than verified by
any halt-specific step.

## F-05 — High — Config vetoes are silently ignored after first start

Once a `FeatureVotes` table exists in `wallet.db`, the
`[amendments]` / `[veto_amendments]` config sections are ignored with
only a warning log in favour of the database
(`AmendmentTable.cpp:587-627`). An operator who edits the config on
a running node and restarts expecting a veto has done nothing. The
effective control is the `feature` RPC
(`Feature1.cpp:47,78-86`) or direct `wallet.db` surgery. Votes are
persisted via `persistVote` (`AmendmentTable.cpp:723-734`) into
`wallet.db` table `FeatureVotes`
(`src/xrpld/app/rdb/detail/Wallet.cpp:298-313`).

Live evidence: drill D4 run 1, lever 2 — config veto + restart left
the amendment enabled. Two nuances the drill exposed: (a) the
`feature` RPC is the control that actually flips the vote, and the
config veto only changes the vote, never the enabled state — after
the lever-2 restart the node reported the amendment still enabled
with the vote down; (b) `wallet.db` appears only after shutdown, so
a live `FeatureVotes` dump during the run finds no file, and after
the run the table held one row — the subject, Veto=1 (the lever-1
veto persisted; the earlier vote-up row is absent). See
`drills/d4-run1/record.json` and
`scripts/harness/feature_votes_dump.py`. Note the code rule behind
the finding still stands: once `FeatureVotes` exists, config
sections are ignored with only a warning log
(`AmendmentTable.cpp:587-627`); in this run the table did not exist
at restart time, so the config veto was honoured as a vote — and
still could not un-enable.

Impact: the most natural operator action in an incident (edit config,
restart) is a no-op after first start, and the only signal is a
warning log line. Audit the table, not the config.

## F-06 — Medium — 24-hour vote cache delays signal

`TrustedVotes` retains a silent validator's last vote for 24 hours
after last sighting (`AmendmentTable.cpp:172-174`,
`expiresAfter = 24h`), to avoid flapping. Support can therefore
appear to persist for up to a day after a validator stops or changes
its vote.

Impact: during an incident, the vote counts in the `feature` reply
can overstate live support for up to 24 hours. Do not read a
majority's persistence as proof that validators still endorse it.

## F-07 — Medium — Threshold divergence from upstream documentation: 67%, not 80%

Upstream xrpl.org documents "more than 80% support for two weeks".
This tree implements 67/100 with a strictly-greater comparison
post-fix (`SystemParameters.h:85`,
`AmendmentTable.cpp:372-376`; threshold computed at
`AmendmentTable.cpp:326-341`). The in-tree guide agrees with the code
(`docs/AmendmentDevelopment.md`: "Once 67% of trusted validators
vote yes for 2 weeks, the amendment activates"). Any drill
expectation or report text that says "80%" is wrong for this tree.

Model evidence: scenario S6 — the 7-of-10 case passes under the 67%
rule (threshold 6, 7 > 6) and would fail under an 80% reading;
the 2-of-3 case fails under the strictly-greater rule (threshold 2,
2 > 2 is false). See `outputs/amendment_scenarios.json`.

Impact: an operator planning a veto campaign against an 80%
threshold would over-estimate the support needed to stop an
amendment — and under-estimate how few validators can push one
through.

## F-08 — Medium — One validator cannot halt the network or stop an amendment

Activation needs strictly more than the threshold share of *trusted*
validations held for the full hold time, and consensus needs quorum
(`RCLConsensus.cpp:366-376` checks `validations.size() >= quorum()`
before amendment voting). A single node can only stop itself (the
`stop` RPC), veto its own vote, or get itself amendment-blocked.

Impact: emergency response is inherently multi-operator. A lone
operator's veto is necessary but never sufficient on a network with
more than one validator.

## F-09 — Medium — Amendment-blocked is local, not a network circuit breaker

When a validated ledger enables an amendment this build does not
support, the node logs an error, sets `amendment_blocked`, drops to
`CONNECTED` mode and stops validating
(`LedgerMaster.cpp:311-317`, `NetworkOPs.cpp:1830-1845`,
`RCLConsensus.cpp:1025-1030`). It keeps serving RPC and ledger data,
and `server_info` surfaces the state with advance warnings for
unsupported majorities (`NetworkOPs.cpp:2647-2673,2811-2812`).

Impact: the block protects one outdated node from following a bad
fork. It does nothing to stop the amendment on the network and gives
no signal to other validators. Recovery is an upgrade (runbook
path b), not a network action.

## F-10 — Low — Pre-fix threshold quirk (legacy path)

Before `fixAmendmentMajorityCalc` activates, the threshold is 204/256
with a `>=` comparison, so an amendment could activate on slightly
under 80% (`AmendmentTable.cpp:367-371`). In a fresh lab genesis this
fix is enabled from the start (it is `DefaultYes`,
`features.macro:104`), so the lab runs the post-fix rule; the pre-fix
path matters only when replaying old ledgers.

Model evidence: scenario S6, 204-of-256 pre-fix check.

## F-11 — Low — No "disable" or "emergency stop" keyword anywhere in the implementation

Search for `emergency` across `src/`, `include/`, `cfg/` returns only
documentation mentions (an "emergency release" note in
`docs/UPSTREAM_HARDENING_1.0.9.md`, an "emergency fix" note in
`docs/MANIFEST_FLOOD_HOTFIX.md`, and dynamic-UNL design documents
about emergency UNL fallback). No code implements an emergency stop.
Verified by `scripts/harness/inventory_check.py` against the vendored
sources: 0 `emergency` hits in vendored code, and the only `halt` hit
is the unrelated `OrderBookDB.cpp:110` use.

## F-12 — Informational — Drill-subject gating is observable, but only through trusted validations

`PF_ValidatorVoteTracking` (`Supported::yes`, `DefaultNo`,
`features.macro:46`) gates vote tracking in three places:
`ValidatorVoteTracker::isEnabled`
(`ValidatorVoteTracker.cpp:160-162`) returns
`rules.enabled(featurePF_ValidatorVoteTracking)`; `doVoting`
returns early while disabled (`ValidatorVoteTracker.cpp:50-54`) and
otherwise generates one `ttVALIDATOR_VOTE` pseudo-transaction per
trusted validator per ledger (`ValidatorVoteTracker.cpp:75-127`);
`Change::applyValidatorVote` creates `ltVALIDATOR_VOTE_STATS` ledger
objects (`Change.cpp:552-...`). Votes are recorded only for trusted
validations (`RCLValidations.cpp:197-216`), and a user cannot submit
a `ValidatorVote` transaction directly: `Change` pseudo-transactions
require account zero, fee zero, sequence zero and no signature
(`Change.cpp:53-94`).

Live evidence: drill D1 run 2 records whether `ValidatorVote`
pseudo-transactions appear in ledgers after activation, and in which
topology. See `drills/d1-run2/record.json`. The answer depends on
the network ID (finding F-13): on network 0, ledgers 514–516
contained zero `ValidatorVote` pseudo-transactions; on network
2025 the same procedure produced exactly one per ledger
(`drills/d1-run2-net2025/record.json`). Before activation, ledger 2
contained zero in every run.

Impact: the subject's effect is real but narrow — it is a vote
accounting feature, not a consensus rule change — and its
observability depends on trusted validations reaching the tracker
and on the network ID (F-13).

## F-13 — High — The drill subject's observable effect is broken on legacy networks (NetworkID preflight rejection)

`ValidatorVoteTracker::doVoting`
(`ValidatorVoteTracker.cpp:75-127`) unconditionally sets the
`NetworkID` field on every `ttVALIDATOR_VOTE` pseudo-transaction it
generates (`obj.setFieldU32(sfNetworkID, app_.config().NETWORK_ID)`).
But `preflight0` (`src/xrpld/app/tx/detail/Transactor.cpp:56-68`)
rejects any transaction carrying a `NetworkID` field on networks
with ID ≤ 1024 ("legacy networks ... cannot specify NetworkID in
txn"), returning `telNETWORK_ID_MAKES_TX_NON_CANONICAL`. The
preflight check explicitly applies to pseudo-transactions that carry
the field (`!isPseudoTx(ctx.tx) ||
ctx.tx.isFieldPresent(sfNetworkID)`). So on every legacy network —
XRPL mainnet (0), testnet (1), and any lab network with ID 0 — the
tracker's pseudo-transactions are generated and then rejected at
preflight, and the amendment's entire observable effect never
reaches a ledger. On networks with ID > 1024 the field is required
and must match, so the same code works there.

Live evidence: drill D1 run 2 (network 0) — the tracker generated
the pseudo-transactions ("addItem result: success", ledgers
514–516) but each failed preflight
(`ValidatorVote: preflight0 failed with
telNETWORK_ID_MAKES_TX_NON_CANONICAL`, three times in the node
log) and the `ledger` RPC returned empty transaction lists for
514–516. The confirmation run on network 2025 (same procedure)
produced exactly one `ValidatorVote` pseudo-transaction in each of
ledgers 514–516. See `drills/d1-run2/record.json` and
`drills/d1-run2-net2025/record.json`.

Impact: on the networks operators actually run (IDs 0–1024), the
amendment enables but does nothing observable — vote accounting
never lands on-ledger. The fix is one line: only set `sfNetworkID`
when `NETWORK_ID > 1024`. Note the PostFiat testnet itself uses
network ID 2025, where the effect works; the bug bites any
deployment on a legacy network ID.

## F-14 — Medium — The fork changed the amendment threshold without updating its own unit test

`AmendmentTable_test.cpp` hard-codes the upstream 80% threshold
("Detect majority at 80%, enable later", line 835; "13 => 13/16 =
0.8125 => > 80%", line 873; "12/16 = 0.75 => < 80%", line 965)
while this tree implements 67/100 strictly greater
(`SystemParameters.h:85`). The voting logic follows the fork's 67%
rule correctly — drill D1 run 1 recorded a majority at 1/1
validations — but the test's `majority.empty()` expectations fail
wherever the 67% boundary falls below the 80% one.

Live evidence: `AmendmentTable` suite against the reference build —
exit 1, 17 cases, 1,179 tests, 64 failures: detectMajority 8,
lostMajority 2, changedUNL 3, validatorFlapping 51. The companion
`Feature` suite passes cleanly (exit 0, 10 cases, 3,797 tests,
0 failures). See `drills/unit-suites/record.json` and the suite
logs `drills/unit-suites/AmendmentTable.log`,
`drills/unit-suites/Feature.log`.

Impact: the fork ships with a red amendment test suite on the
pinned commit. Any future change to the voting path cannot be
validated by the suite as-is, and a reader who runs the tests gets
64 failures that look like a broken build rather than a stale
threshold. The fix is to update the test's expectations to 67%.
