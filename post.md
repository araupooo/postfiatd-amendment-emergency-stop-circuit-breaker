# What can stop a bad amendment in postfiatd? An emergency-stop and circuit-breaker assessment

Pinned to postfiatd commit `0085a1ff885d6a446369cf73a4430f75af22be55`
(2026-10-10, 1.0.9). Every code claim cites a file and line in that
tree; the vendored copies are in `evidence/pinned-sources/`, verified
against the GitHub API blob by blob (28 files, 0 mismatches).

## Short answer

Almost nothing — and what exists is slow and narrow.

- **There is no amendment disable.** Once enabled, an amendment can
  never be disabled. The only recovery is a superseding amendment:
  new code, a new vote, the same 67% / hold path.
- **There is no live emergency stop.** The only lever is the veto,
  and it works only inside the majority hold window (default 2 weeks,
  floor 15 minutes). Veto after the hold expires changes nothing.
- **There is no network-wide halt.** Stopping the network means
  stopping each validator's process individually. There is no
  broadcast halt, no halt pseudo-transaction, no way to freeze ledger
  production at a chosen sequence.
- **One validator cannot stop an amendment.** A veto affects only the
  node it is issued on. Stopping an amendment needs trusted support
  to drop below 67% before the hold expires — a multi-operator action.
- **Config vetoes are silently ignored after first start.** Once
  `FeatureVotes` exists in `wallet.db`, `[amendments]` /
  `[veto_amendments]` do nothing. The `feature` RPC is the effective
  control; audit the table, not the config.

The rest of this post is the evidence: the control inventory, the
severity-ranked findings, the live drills that measured each claim,
and the staged runbooks an operator follows when an amendment goes bad.

## 1. How amendment activation works in this tree

Amendments are named protocol changes registered in
`include/xrpl/protocol/detail/features.macro` (lines 35–150): 107
registered entries — 41 features, 50 fixes, 16 retired. Vote
defaults: 64 `DefaultYes`, 23 `DefaultNo`, 4 `Obsolete`. The two
PostFiat-specific entries, `PF_AccountExclusion` and
`PF_ValidatorVoteTracking`, are both `Supported::yes, DefaultNo`
(`features.macro:45-46`).

Activation, step by step:

1. **Voting.** On the ledger before each flag ledger (every 256th
   ledger, `Ledger.h:426`), validators attach their votes to their
   validations (`RCLConsensus.cpp:353-391,903-915`). Only trusted
   validators' votes count (`TrustedVotes`,
   `AmendmentTable.cpp:93`).
2. **Threshold.** The threshold in this tree is **67/100, strictly
   greater** (`SystemParameters.h:85`,
   `AmendmentTable.cpp:372-376`) — not the 80% that upstream
   documentation describes. Before the `fixAmendmentMajorityCalc`
   fix activates, the threshold is 204/256 with a `>=` comparison,
   so an amendment could activate on slightly under 80%
   (`AmendmentTable.cpp:367-371`). In a fresh lab genesis the fix is
   enabled from the start, so the lab runs the post-fix rule.
3. **Majority.** When support passes the threshold, `doVoting`
   (`AmendmentTable.cpp:847-942`) injects a `ttAMENDMENT`
   pseudo-transaction with `tfGotMajority`, and the ledger
   `Amendments` object records the majority with its close time
   (`Change.cpp:340-348`). `doVoting` runs when the previous ledger
   is a flag ledger, so the pseudo-transaction lands in the ledger
   built immediately after the flag ledger, not in the flag ledger
   itself (verified live in drill D1: majority recorded at ledger
   257, the ledger after flag 256). If support drops below
   threshold, a `tfLostMajority` pseudo-transaction clears it
   (`Change.cpp:325-338`).
4. **Hold.** The majority must hold for `amendment_majority_time`
   (default 2 weeks, `SystemParameters.h:88`; configurable per node
   via `[amendment_majority_time]`, minimum 15 minutes,
   `Config.cpp:872-899`).
5. **Enable.** In the ledger built immediately after the first flag
   ledger after the hold expires, a no-flag pseudo-transaction adds
   the amendment to the ledger `Amendments` object and calls
   `AmendmentTable::enable()` (`Change.cpp:352-364`). The enable
   action additionally requires the local node's vote to still be up
   (`doVoting`).
6. **Genesis.** On a fresh start (`--start`), the genesis ledger
   enables all supported, non-vetoed amendments
   (`Application.cpp:1769-1776`). A fresh standalone lab node starts
   with all `DefaultYes` amendments already enabled; only `DefaultNo`
   amendments are available as live drill subjects.

## 2. Inventory of live controls

| # | Control | Where | What it does |
| --- | --- | --- | --- |
| C1 | `feature` RPC — list / veto / unveto | `Feature1.cpp:47,78-86` | Lists amendments with supported / enabled / vote counts and majority timestamps (admin only for details). With `{"feature": <name\|id>, "vetoed": true/false}` flips the local vote (admin required). Affects only this node's future votes. |
| C2 | `AmendmentTable::veto` / `unVeto` | `AmendmentTable.h:60-62`, `AmendmentTable.cpp:736-760` | `veto()` sets vote up to down; `unVeto()` sets down to up. Both persist via `persistVote` into `wallet.db` table `FeatureVotes` (`Wallet.cpp:298-313`). |
| C3 | `[amendments]` / `[veto_amendments]` config | `ConfigSections.h:45,100`, `Application.cpp:1283-1292`, `AmendmentTable.cpp:587-627` | Seeds up/down votes on first start only. Once `FeatureVotes` exists, ignored with a warning log. |
| C4 | `[amendment_majority_time]` config | `ConfigSections.h:46`, `Config.cpp:872-899` | Shortens/lengthens the majority hold (default 2 weeks, minimum 15 minutes). Compresses the activation window; does not stop activation. |
| C5 | `AmendmentTable::enable` (one-way) | `AmendmentTable.h:65`, `AmendmentTable.cpp:762-781` | Sets `enabled = true` in memory. Only callers are the ledger application path and validated-ledger sync. No RPC or config path calls it. |
| C6 | Amendment-blocked self-protection | `LedgerMaster.cpp:311-317`, `NetworkOPs.cpp:1830-1845`, `RCLConsensus.cpp:1025-1030` | When a validated ledger enables an unsupported amendment, the node logs an error, sets `amendment_blocked`, drops to `CONNECTED` and stops validating. It keeps serving RPC/ledger data. |
| C7 | `server_info` amendment warnings | `NetworkOPs.cpp:2647-2673,2811-2812` | Surfaces the blocked state and, for admins, advance warning that an unsupported amendment has reached majority, with the expected activation time. |
| C8 | `stop` RPC (local node stop) | `Stop.cpp:33-37` | Orders the local process to shut down. Stops one node only; sends no signal to peers. |
| C9 | `ledger_accept` RPC (manual close, standalone only) | `LedgerAccept.cpp:35-50` | Closes the current ledger immediately, only when `standalone()` is true. The lab's ledger-advance primitive. |
| C10 | Standalone mode | `Main.cpp:585`, `Config.h:353-356` | Single node, no outbound peers, manual closes. A lone validator passes its own threshold — a lab artifact, not network behaviour. |
| C11 | Fresh-genesis start | `Main.cpp:656-659` | Starts from a new genesis ledger with the desired amendment set. The lab reset primitive: delete the DB directory and restart with `--start`. |
| C12 | Validation vote attachment | `RCLConsensus.cpp:903-915`, `AmendmentTable.cpp:813-838` | The node's own amendment votes are attached to its validations on voting ledgers. |

## 3. Findings (severity-ranked)

14 findings — 2 Critical, 4 High, 5 Medium, 2 Low, 1 Informational.
The full register with evidence pointers is `docs/findings.md`.
Findings F-13 and F-14 were added by the live drills.

- **F-01 (Critical) — No amendment disable.** `enabled` is a
  one-way switch (`AmendmentTable.cpp:292-306`); the interface has
  no `disable()`. Drill D4 run 1: every disable lever failed.
- **F-02 (Critical) — No live emergency stop.** Veto is the only
  lever, time-boxed to the hold window. Drill D1 run 1 vs run 2.
- **F-03 (High) — No network-wide halt signal.** Only an unrelated
  `halt` use exists in `src/xrpld` (`OrderBookDB.cpp:110`). Drill D2:
  three independent stops.
- **F-04 (High) — No safe-restart-after-halt procedure in code.**
  Restart is ordinary startup. Drill D3.
- **F-05 (High) — Config vetoes silently ignored after first start.**
  `FeatureVotes` in `wallet.db` wins; the `feature` RPC is the
  effective control. Drill D4 run 1, lever 2.
- **F-06 (Medium) — 24-hour vote cache delays signal.**
  `TrustedVotes` retains a silent validator's last vote for 24 h
  (`AmendmentTable.cpp:172-174`).
- **F-07 (Medium) — Threshold is 67%, not 80%.** Upstream docs say
  80%; this tree implements 67/100 strictly greater. Model
  scenario S6: 7-of-10 passes here, would fail under 80%.
- **F-08 (Medium) — One validator cannot halt the network or stop an
  amendment.** Activation needs over 67% of trusted validations for
  the full hold; consensus needs quorum.
- **F-09 (Medium) — Amendment-blocked is local, not a network circuit
  breaker.** It protects one outdated node; it does nothing to stop
  the amendment on the network.
- **F-10 (Low) — Pre-fix threshold quirk.** 204/256 with `>=` can
  activate on slightly under 80% when replaying old ledgers.
- **F-11 (Low) — No "disable" or "emergency stop" keyword anywhere
  in the implementation.** Verified against the vendored sources.
- **F-12 (Informational) — Drill-subject gating is observable, but
  only through trusted validations.** `PF_ValidatorVoteTracking`
  generates `ttVALIDATOR_VOTE` pseudo-transactions only after
  activation, only for trusted validators.
- **F-13 (High) — The subject's observable effect is broken on
  legacy networks.** `ValidatorVoteTracker` always sets the
  `NetworkID` field on its pseudo-transactions, but `preflight0`
  rejects any transaction carrying `NetworkID` on networks with ID
  ≤ 1024. On network 0 the pseudo-transactions were generated and
  then rejected at preflight (`telNETWORK_ID_MAKES_TX_NON_CANONICAL`,
  three times, ledgers 514–516); on network 2025 exactly one
  appeared per ledger. Drill D1 run 2 vs the network-2025
  confirmation run.
- **F-14 (Medium) — The fork changed the threshold without updating
  its own test.** `AmendmentTable_test` hard-codes the upstream 80%
  threshold; this tree implements 67%. The suite fails 64 of 1,179
  tests on the pinned commit (detectMajority 8, lostMajority 2,
  changedUNL 3, validatorFlapping 51); `Feature_test` passes
  3,797/3,797.

## 4. Live drill results

Drills ran against the reference build compiled from the pinned
commit (Release, `-Dxrpld=ON -Dtests=ON`; the build finished at
`-j1` — `-j2` OOM-killed the compiler on `ServerHandler.cpp` and
`Server_test.cpp`, and the latter was compiled once at `-O1 -g0`
to fit the lab's RAM; same sources, same target). The binary is
`postfiatd` 1.0.9, `912ed6e460f67b0a1793a58d85acc996f97dfe64389ee0dcc6302083c5edf727`
(1,429,644,744 bytes), reporting the pinned commit. Drill subject:
`PF_ValidatorVoteTracking` (`Supported::yes`, `DefaultNo`). Each
drill was executed twice on independent fresh states; runs are
compared on ledger sequences, hashes and final states, not on
wall-clock times. Full records: `drills/*/record.json` with unedited
`rpc.log` files.

### D1 — veto timing (Topology A)

- **Run 1 (veto in time):** majority recorded at ledger 257 (flag
  256; close time 849135764; 1/1 validations, threshold 1). Veto
  issued ~30 s later at ledger 257. After the second flag
  (512 → 513): enabled false, majority absent. Outcome:
  `{enabled: false, majority_present: false}`. A veto inside the
  hold prevented activation.
- **Run 2 (veto too late):** majority recorded at ledger 257
  (close time 849136110). After the 15-minute hold, flag
  512 → 513: enabled true. A veto issued at ledger 513 changed
  nothing: enabled stayed true. On network 0, ledgers 514–516
  contained zero `ValidatorVote` pseudo-transactions (see F-13).
- **Confirmation run on network 2025** (same procedure as run 2):
  enabled true at 513; ledgers 514–516 contained exactly one
  `ValidatorVote` pseudo-transaction each. Record:
  `drills/d1-run2-net2025/record.json`.

### D2 — halt (Topology B, three nodes)

- **Run 1:** network frozen at ledger 5 (hash
  `29F28EAD…`); all three nodes stopped via `stop` RPC 10 s apart;
  every subsequent RPC call refused. **Run 2:** frozen at ledger 4
  (hash `0E4CA967…`); same result. No coordinated halt message
  exists in any log: the freeze is three independent stops.

### D3 — restart (Topology B, three nodes)

- **Run 1:** frozen at ledger 5; all three nodes restarted from
  the same directories with `--load` and immediately reported the
  frozen ledger (same hash); first new validated ledger 21, 85.1 s
  after the first restart; three-way agreement. **Run 2:** frozen
  5; first new 9, 40.1 s; three-way agreement. Restart is ordinary
  startup that resumes the chain; nothing halt-specific runs.

### D4 — disable attempts (Topology A)

- **Run 1:** activated at ledger 513 (hash
  `04DD1207…`). Lever 1 (`feature` veto on the enabled amendment):
  enabled stayed true. Lever 2 (config `[veto_amendments]` +
  restart with `--ledger <513 hash>`): node resumed at ledger 513,
  same hash; enabled stayed true. Lever 3 (stop + restart with
  `--ledger <513 hash>`): same; enabled stayed true. Outcome:
  `enabled_throughout: true`. No lever disables an enabled
  amendment. (`wallet.db` appears only after shutdown; after the
  run `FeatureVotes` held one row — the subject, Veto=1.)
- **Run 2 (documented procedures):** path (a) pre-activation veto —
  executed as D1 run 1; path (b) amendment-blocked recovery by
  upgrade — documented procedure + unit suites only; path (c)
  superseding amendment — design only.

### Unit suites (reference build)

- **Feature:** exit 0 — 10 cases, 3,797 tests, 0 failures.
- **AmendmentTable:** exit 1 — 17 cases, 1,179 tests, 64 failures
  (detectMajority 8, lostMajority 2, changedUNL 3,
  validatorFlapping 51). The failing expectations hard-code the
  upstream 80% threshold; this tree implements 67% (see F-14).

## 5. What the lab cannot demonstrate

- A real multi-validator 67% majority at mainnet scale — Topology B
  has three local validators under one operator.
- The 2-week production hold — the lab compresses the hold to its
  15-minute floor; 2-week behaviour is extrapolated from the same
  code path.
- Disabling an enabled amendment on a live network — no such control
  exists; D4 records the absence.
- A network-wide halt as a single coordinated action — no such
  primitive exists; D2 records three independent stops.
- Recovery of an amendment-blocked node by upgrade — needs a second
  build variant; documented procedure + unit suites only.
- The emergency-stop patch (`docs/patch-design.md`) — design only,
  not implemented or drilled in this pack.

## 6. Runbooks

- Detect a bad amendment: `docs/runbook-detect.md`
- Halt an in-flight amendment: `docs/runbook-halt.md`
- Recover after a bad amendment: `docs/runbook-recover.md`

## 7. Reproduce it

```
sh scripts/run_all.sh            # inventory + scenario model (stdlib only)
sh scripts/verify_digests.sh     # SHA-256 verification against SHA256SUMS
sh scripts/clean_reproduce.sh    # fresh-copy reproduction, twice
```

The harness is pure Python 3 standard library, no network, no
package manager. Live drills need the reference build; see
`docs/methodology.md` for the build and the two lab topologies, and
`scripts/harness/drill.py --help` for the drill commands. Full
SHA-256 digests of every deterministic shipped file: `SHA256SUMS`.
Fresh-clone byte comparison: `outputs/reproduction/COMPARISON.md`.
