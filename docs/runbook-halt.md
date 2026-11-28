# Runbook: halt an in-flight amendment

Stage 2 of the staged detect / halt / recover sequence. Use when the
detect runbook found an amendment with a recorded majority that has
not yet enabled, inside the hold window.

All file:line citations are pinned to commit
`0085a1ff885d6a446369cf73a4430f75af22be55`.

## The only lever: veto

There is no emergency stop, no disable, and no network-wide halt in
this tree. The only intervention is the veto: it flips this node's
vote from up to down (`AmendmentTable::veto`,
`AmendmentTable.cpp:736-760`), persists the vote in `wallet.db`
(`FeatureVotes`), and the node's future validations stop voting for
the amendment (`doValidation`, `AmendmentTable.cpp:813-838`). At the
next flag ledger, if support has dropped below threshold, the ledger
majority is cleared with `tfLostMajority`
(`Change.cpp:325-338`). The enable action additionally requires the
local vote to still be up (`doVoting`, `AmendmentTable.cpp:847-942`),
so a veto also blocks the enable directly.

Veto works only while the hold is running. Once the hold expires and
the enabling pseudo-transaction is applied, a veto changes nothing.

## Step 1 — veto on this node (immediately)

```
# Admin only. Returns the amendment state after the change.
curl -s -X POST http://127.0.0.1:5005/ -d \
  '{"method":"feature","params":[{"feature":"PF_ValidatorVoteTracking","vetoed":true}]}'
```

Replace the feature name with the suspect amendment. Verify the reply
shows `vetoed: true` and `enabled: false`. The vote is persisted at
once — a restart does not resurrect it.

Do NOT edit `[veto_amendments]` in the config and restart instead:
once `FeatureVotes` exists in `wallet.db`, the config sections are
ignored with only a warning log (`AmendmentTable.cpp:587-627`).
That path is the single most likely way to believe you vetoed while
having done nothing. Confirm with the dump script:

```
python3 scripts/harness/feature_votes_dump.py /path/to/db/
```

## Step 2 — veto on every validator you operate

A veto affects only the node it is issued on (`Feature1.cpp:47,78-86`).
One validator cannot stop an amendment: activation needs strictly
more than 67% of *trusted* validations held for the full hold time
(`AmendmentTable.cpp:372-376`), and consensus needs quorum
(`RCLConsensus.cpp:366-376`). Repeat step 1 on every validator under
your control, and contact the operators of the others. The amendment
loses its majority only when total trusted support drops to or below
the threshold.

## Step 3 — confirm the majority is cleared

Wait for the next flag ledger (every 256th ledger, `Ledger.h:426`),
then read the `Amendments` object again (detect runbook, step 1).
Success is the `Majorities` entry for the amendment being gone and
the `feature` reply showing `enabled: false` with no `majority`
timestamp. If the entry is still there, support has not dropped
below threshold — more validators must veto, or the hold is still
running and the next flag ledger has not passed yet.

## Step 4 — if the window has already closed

Do not keep vetoing in the hope that it helps: an enabled amendment
cannot be disabled by any lever in this tree. Go to the recover
runbook. The honest options are a superseding amendment (new code,
new vote, same 67% / hold path) or, for an unsupported amendment on
an outdated node, an upgrade.

## Step 5 — halting the network itself (last resort)

There is no halt primitive. Stopping the network means stopping each
validator's process individually — `stop` RPC (admin) per node
(`Stop.cpp:33-37`), or SIGTERM — and hoping operators act. There is
no broadcast halt command, no halt pseudo-transaction, and no way to
freeze ledger production at a chosen sequence (drill D2). A stop
freezes only the node it is issued on; the network continues with the
validators that keep running, and resumes by ordinary startup when
enough validators restart (drill D3). Do not mistake three
independent stops for a coordinated halt.

## Timing (lab numbers; production scales with the hold)

- Lab hold floor: 15 minutes (`[amendment_majority_time] 15 minutes`).
- Production default hold: 2 weeks.
- One flag interval: 256 ledgers (~4–5 minutes of scripted
  `ledger_accept` closes in a standalone lab node).
- Full activation at the lab floor: roughly 25–40 minutes wall clock.
- Drill D1 run 1 (veto in time) and run 2 (veto too late) are the
  measured demonstrations of this runbook: see `drills/d1-run1/` and
  `drills/d1-run2/`.
