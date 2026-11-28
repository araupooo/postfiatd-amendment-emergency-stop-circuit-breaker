# Methodology

## Pinning

Every code claim in this pack is pinned to postfiatd commit
`0085a1ff885d6a446369cf73a4430f75af22be55` (2026-10-10, 1.0.9).
The pinned tree was verified three ways: local checkout HEAD, GitHub API
commit payload (message, author, parents, tree SHA
`78944f75f2156312289ee341e5d23a2fb34fba28`), and per-file blob size
against the GitHub API for all 28 vendored files (0 mismatches).
See `PINNED-SOURCES.md` and `evidence/pinned-tree-manifest.json`.

A 38-hex string circulated with this assessment is not a valid SHA-1
and resolves nowhere; no claim in this pack is pinned to it.

## Static analysis

The inventory (`outputs/inventory_check.json`) is produced by
`scripts/harness/inventory_check.py` from the vendored sources alone:
file integrity (size, git blob SHA-1, SHA-256), the amendment census in
`features.macro` (107 entries), the 67/100 and 204/256 thresholds in
`SystemParameters.h`, the one-way enable comment in
`AmendmentTable.cpp:292-306`, the absence of any `disable()` member on
the `AmendmentTable` interface, the absence of `emergency` in vendored
code, and the single unrelated `halt` use in `OrderBookDB.cpp`.

## Simulation (SIMULATED)

`scripts/harness/amendment_model.py` implements the activation rules
exactly as written in the pinned tree (flag ledgers every 256 ledgers;
post-fix threshold strictly greater than floor(N * 67 / 100) with a
single-validator `>=` exception; majority recorded by `tfGotMajority`,
cleared by `tfLostMajority`, enabled by a no-flag pseudo-transaction
once the hold expires and the local vote is still up; enable is
one-way). It runs six scenarios (S1–S6) on a deterministic simulated
clock (fixed epoch, 4 simulated seconds per ledger, 15-minute lab hold
floor). The model executes the rules; it does not execute the node.
Its outputs are byte-identical on every run
(`outputs/amendment_scenarios.json`).

## Live drills (MEASURED)

Drills D1–D4 run against the reference build compiled from the pinned
commit (Release, `-Dxrpld=ON -Dtests=ON`; the build finished at
`-j1` — `-j2` OOM-killed the compiler on `ServerHandler.cpp` (peak
3,173 MB RSS) and `Server_test.cpp` (peak 5,011 MB RSS), and the
latter was compiled once at `-O1 -g0` to fit the lab's RAM; same
sources, same target. The binary is `postfiatd`, not `xrpld`).
Build log `../build.log` — outside the pack, kept with the task
record.
`scripts/harness/drill.py` drives the node over JSON-RPC and records
every request and reply unedited in `drills/<drill>/rpc.log`, plus a
structured `record.json` per run. Each drill is executed twice on
independent fresh states. Lab time for four drills × two runs is roughly
half a day excluding the build; wall-clock times are not deterministic
(ledger-close cadence, 15-minute hold), so runs are compared on ledger
sequences, hashes and final states, not on wall times.

Lab topologies:

- Topology A — single standalone node (`--standalone --start`),
  `[amendment_majority_time] 15 minutes`, manual ledger closes via
  `ledger_accept`. A lone validator passes its own threshold
  (single-validator `>=` exception, `AmendmentTable.cpp:372-374`), so
  activation here proves the mechanism, not network-level majority
  behaviour. Three harness facts matter for reproducing the runs:
  the node must list its own validation public key in `[validators]`
  (without it the trusted set is empty and `doVoting` never runs, so
  no majority can ever be recorded); amendment pseudo-transactions
  land in the ledger built *after* a flag ledger, so state must be
  read at flag+1, and the majority's close time is set by that
  ledger; and a standalone restart resumes the chain only with
  `--ledger <hash>` — a plain restart starts a fresh genesis
  (`START_UP` defaults to `NORMAL`), and `--load` fails because
  standalone-closed ledgers are never written to the relational DB
  (`ledger.db` `Ledgers` = 0 rows), so `getLastFullLedger` finds
  nothing.
- Topology B — three validating nodes on localhost, distinct validator
  keys, data directories and ports, mutual trust via `[validators]`,
  same 15-minute hold. Required for any claim about multi-validator
  behaviour (quorum, majority loss, halt/restart coordination).
  Restarts use `--load`, which works here because network-validated
  ledgers are recorded in `ledger.db`.

Drill subject: `PF_ValidatorVoteTracking` (`Supported::yes`,
`DefaultNo`, `features.macro:46`). Its effect is observable: while
disabled, `ValidatorVoteTracker::doVoting` returns early
(`ValidatorVoteTracker.cpp:50-54`) and no `ttVALIDATOR_VOTE`
pseudo-transactions appear in ledgers; after activation it generates
one per trusted validator per ledger (`ValidatorVoteTracker.cpp:75-127`)
and `ltVALIDATOR_VOTE_STATS` objects are created (`Change.cpp:552-...`).
Votes are recorded only for trusted validations
(`RCLValidations.cpp:197-216`), so in Topology A the pseudo-transaction
observable depends on whether the standalone node's own validation
counts as trusted — the drills record what actually happens rather
than assuming it. One more dependence the drills exposed: whether a
generated pseudo-transaction *lands* in a ledger depends on the
network ID. The tracker always sets the `NetworkID` field, and
`preflight0` rejects any transaction carrying it on networks with
ID ≤ 1024 — so on network 0 the transactions were generated and
then rejected (`telNETWORK_ID_MAKES_TX_NON_CANONICAL`), while on
network 2025 exactly one appeared per ledger after activation
(finding F-13; confirmation run `drills/d1-run2-net2025/`).

## Label discipline

Every substantive claim carries one label:

- **MEASURED** — executed on the reference build; the drill record is
  cited.
- **SIMULATED** — produced by the model without live execution; the
  scenario id is cited, with what was simulated and why.
- **UNTESTABLE** — no control exists, or the claim cannot be executed in
  this lab; never inferred. Unsupported capabilities are labelled
  UNTESTABLE, not described as if they worked.

## Digest rules

`SHA256SUMS` covers every deterministic shipped file. Two files are
excluded, because they are run artefacts by design:

- `outputs/run_all.log` — contains run timestamps.
- `outputs/reproduction/COMPARISON.md` — contains the reproduction run's
  own timestamps and paths.

`sh scripts/verify_digests.sh` verifies the rest. `COMPARISON.md` is
produced by running `scripts/clean_reproduce.sh` twice in fresh copies;
both runs must be byte-identical.

## Limitations

- The lab compresses the majority hold to its 15-minute floor via
  `[amendment_majority_time]`; the 2-week production hold is
  extrapolated from the same code path, not executed.
- Topology B has three local validators under one operator: it
  demonstrates quorum mechanics, not independent-operator voting.
- A real multi-validator 67% majority is not demonstrated at mainnet
  scale.
- D4 recovery path (b) (amendment-blocked node recovery by upgrade) is
  a documented procedure plus unit-suite evidence only — it needs a
  second build variant and was not executed live.
- D4 recovery path (c) (superseding amendment) is design only — no
  in-tree amendment pair demonstrates a supersede.
- The patch in `docs/patch-design.md` is design-only unless stated
  otherwise in that file: it was not compiled or drilled against the
  reference build in this pack.
- A standalone chain cannot be resumed with a plain restart (fresh
  genesis) or with `--load` (the relational DB holds no ledgers for
  standalone-closed chains); the drills resume with
  `--ledger <hash>`, which loads the chain from the NodeStore.
- `wallet.db` appears only after a node shuts down; a live
  `FeatureVotes` dump during a run finds no file (drill D4 run 1).
  The post-run table held one row — the subject, Veto=1.
