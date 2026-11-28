# Patch design: minimal live amendment emergency stop

Status: **design only**. This patch was not implemented, compiled, or
drilled against the reference build in this pack. It is a reviewed
design plus a unified-diff-shaped specification, so that the work is
reproducible — not a claim that the change exists or works. If it is
implemented later, drill D1 becomes its acceptance drill (veto path
replaced by the stop path, same timing structure) and D4 run 1 must
still show refusal after activation.

All file:line citations are pinned to commit
`0085a1ff885d6a446369cf73a4430f75af22be55`.

## Goal

Give an admin a control that, inside the majority hold window, removes
a pending majority and prevents activation, and that is durable across
restarts. It does not disable an enabled amendment (finding F-01) and
does not add a network-wide halt (finding F-03).

## Why a new control, not just veto

Veto already flips the local vote, and the enable action already
requires the local vote to be up (`doVoting`,
`AmendmentTable.cpp:847-942`). What veto does not do:

- It does not distinguish "I changed my mind" from "stop this
  amendment": the vote flip is silent in the ledger and in the
  node's own reporting.
- It does not force a `tfLostMajority` when the ledger already holds
  a majority but the local validator set has not yet re-voted below
  threshold: `doVoting` emits `tfLostMajority` only when the
  *trusted validations* say no (`!hasValMajority && hasLedgerMajority`).
  A single operator's veto changes its own validation, but if the
  other trusted validators keep voting yes, the majority stands.
- It is not auditable as an emergency action: there is no record that
  a stop was ordered, by whom, or when.

The stop makes the operator's intent explicit, durable, and visible,
and forces the majority-clearing pseudo-transaction.

## Changes

### 1. `src/xrpld/app/misc/AmendmentTable.h`

Add alongside `veto` / `unVeto` (lines 60–62):

```cpp
virtual bool emergencyStop(uint256 const& amendment) = 0;
virtual bool isEmergencyStopped(uint256 const& amendment) const = 0;
```

### 2. `src/xrpld/app/misc/detail/AmendmentTable.cpp`

- Add an `emergencyStopped` flag to `AmendmentState` (lines 292–306).
- `emergencyStop()` sets the flag, forces the vote to `down`, and
  persists it (extend the `FeatureVotes` row or add a column — see
  item 5). Returns false, with no state change, if the amendment is
  already enabled: the stop cannot undo finding F-01, and the refusal
  must be explicit.
- `doVoting()` (lines 847–942) skips stopped amendments and, if a
  majority is already recorded in the ledger, emits `tfLostMajority`
  so `Change::applyAmendment` clears it — even when the trusted
  validations still show a majority. This is the behaviour veto
  alone cannot guarantee.
- `doValidation()` (lines 813–838) excludes stopped amendments from
  validations.
- `getDesired()` (lines 840–845) excludes them from the genesis set,
  so a stopped amendment is not re-enabled by a fresh `--start`.

### 3. `src/xrpld/rpc/handlers/Feature1.cpp`

Extend `doFeature` with an admin-only emergency-stop parameter, or
add a separate handler (for example
`src/xrpld/rpc/handlers/AmendmentStop.cpp`, registered in
`src/xrpld/rpc/detail/Handler.cpp` as `Role::ADMIN`, like `stop` at
`Handler.cpp:173`). The handler returns the amendment's state before
and after, and refuses with an explicit error when the amendment is
already enabled.

### 4. `src/xrpld/app/tx/detail/Change.cpp`

No change is expected if item 2 emits `tfLostMajority` correctly, but
add a guard: `applyAmendment()` refuses to enable an amendment the
local table marks emergency-stopped, and logs at error level if the
ledger instructs it. This is defence-in-depth for the case where the
majority was recorded before the stop.

### 5. `src/xrpld/app/rdb/detail/Wallet.cpp` / `src/xrpld/app/rdb/Wallet.h`

Persist the stopped flag in `wallet.db` (extend `voteAmendment`,
`Wallet.cpp:298-313`, and `readAmendments`, `Wallet.cpp:262-...`, plus
the `createFeatureVotes` schema at `Wallet.cpp:238-...`) so a restart
does not resurrect the vote. Reuse the existing pattern where config
sections are ignored once `FeatureVotes` exists — document that the
RPC is the effective control after first start (finding F-05 applies
here too).

### 6. Tests

- Extend `src/test/app/AmendmentTable_test.cpp` (suite at line 1304):
  stop before majority; stop after majority recorded but before hold
  expiry (majority cleared); stop after activation (refused, still
  enabled); stop survives a table rebuild from `wallet.db`.
- Extend `src/test/rpc/Feature_test.cpp` for the RPC permission and
  response shape.

### 7. Docs

Add a section to `docs/AmendmentDevelopment.md` stating the stop's
window (before hold expiry only), its persistence, and that it does
not disable an enabled amendment. Update the in-tree 67% / 2-week
text only if the threshold changes; it does not in this patch.

## What this patch deliberately does not do

- It does not add a network-wide halt (finding F-03) or a coordinated
  restart (finding F-04): those need a consensus-level primitive (for
  example a halt pseudo-transaction or a validation flag) and a
  multi-validator specification, which is a separate design with its
  own voting and safety analysis.
- It does not add an amendment disable (finding F-01): un-enabling a
  ledger rule would require a ledger-level state transition and a
  migration path for ledgers that already applied the rule. The
  supported recovery remains a superseding amendment (new code, new
  vote, same 67% / hold path) — the patch only makes the pre-activation
  stop reliable.

## Acceptance (when implemented)

- D1 run 1 with the stop path instead of the veto path: majority
  recorded, stop issued inside the hold, majority cleared at the next
  flag ledger, amendment never enabled.
- D1 run 2 with the stop path: stop issued after hold expiry is
  refused with an explicit error; the amendment stays enabled.
- D4 run 1 unchanged: every disable lever still fails after
  activation, including the new stop.
- Unit suites: the new `AmendmentTable_test` cases pass.
