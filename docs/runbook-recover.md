# Runbook: recover after a bad amendment

Stage 3 of the staged detect / halt / recover sequence. Use when the
amendment is already enabled, or the hold has expired and activation
is unavoidable.

All file:line citations are pinned to commit
`0085a1ff885d6a446369cf73a4430f75af22be55`.

## The starting fact

`AmendmentState.enabled` is a one-way switch: "once an amendment is
enabled it can never be disabled, but it can be superseded by a
subsequent amendment" (`AmendmentTable.cpp:292-306`). There is no
`disable()` on the `AmendmentTable` interface
(`AmendmentTable.h:57-139`), no RPC, no config option, and no code
path that clears `enabled`. Drill D4 run 1 attempted disable by
every available lever — `feature` veto, config veto + restart,
stop + restart — and the amendment stayed enabled through all of
them. Do not spend recovery time re-attempting a lever that has no
code path behind it.

## Path (a) — prevent it in the first place (pre-activation veto)

This is the only recovery that actually removes the bad state, and it
only exists before activation. It is the halt runbook: veto on every
validator you operate, inside the hold window, and confirm the
`Majorities` entry is cleared at the next flag ledger. Drill D1 run 1
is the measured demonstration. If you are reading this runbook after
activation, path (a) is already gone — do not confuse "veto now" with
"recover": a post-activation veto flips a vote for a decision that
has already been taken.

## Path (b) — amendment-blocked node recovery by upgrade

Applies when a validated ledger enabled an amendment this build does
not support. The node protects itself: it logs an error, sets
`amendment_blocked`, drops to `CONNECTED` mode and stops validating
(`LedgerMaster.cpp:311-317`, `NetworkOPs.cpp:1830-1845`). It keeps
serving RPC and ledger data.

Procedure (documented; NOT executed live in this pack — it needs a
second build variant, see the limitations in `docs/methodology.md`):

1. Confirm the blocked state: `server_info` shows
   `amendment_blocked: true` and the warning
   `warnRPC_AMENDMENT_BLOCKED` (`NetworkOPs.cpp:2647-2673,2811-2812`).
2. Obtain a build that supports the amendment (code for it, same or
   newer version). Do not edit the ledger or `wallet.db` to fake
   support — the block is load-bearing: following a ledger whose rules
   the build does not implement is exactly what it protects against.
3. Stop the node (`stop` RPC), replace the binary, start normally
   (no `--start`: the local DB is the resume point, not the problem).
4. On restart the node re-reads the validated ledger, finds the
   amendment supported, clears the blocked state and re-joins
   consensus. Verify with `server_info` (`amendment_blocked` absent)
   and `feature` (the amendment `enabled: true`, `supported: true`).
5. Confirm the node is validating again (`server_info` mode and
   `validated_ledger` advancing with the network).

Unit evidence for the machinery this path relies on:
`drills/unit-suites/` (`AmendmentTable_test`, `Feature_test` against
the reference build).

## Path (c) — superseding amendment (design only)

The supported recovery for an enabled amendment is a new amendment
that changes the behaviour: new code, a new registered name, a new
vote through the same 67% / hold path, and the old amendment stays
listed as enabled in the ledger while the new one takes precedence in
code. No in-tree amendment pair demonstrates a supersede, so this
path is design, not a drill: it is modelled in scenario S4 of
`outputs/amendment_scenarios.json`, not executed live. Budget the full
vote + hold cycle (default 2 weeks) — a supersede is not faster than
the activation it repairs.

## What is NOT a recovery

- `feature` veto after activation: flips a vote, leaves `enabled`
  untouched (drill D4 run 1, lever 1).
- Config veto + restart: ignored once `FeatureVotes` exists
  (drill D4 run 1, lever 2).
- Stop + restart on the same DB: the enabled set is reloaded from the
  ledger (drill D4 run 1, lever 3). On a standalone chain the
  restart must use `--ledger <hash>` — a plain restart starts a
  fresh genesis, and `--load` cannot resume a standalone chain.
- Stopping your own node: removes one validator from consensus; it
  does not remove the amendment from the network, and the network
  continues without you.
- Deleting the DB and restarting with `--start`: a fresh genesis
  re-enables every supported non-vetoed amendment
  (`Application.cpp:1769-1776`) — the bad amendment comes back, and
  the node now disagrees with the network's history.

## After recovery

- Record the amendment, its majority close time, the enable ledger,
  and the recovery path taken, with the ledger hashes. The
  `Amendments` object is the record; keep the `feature` output
  alongside it.
- If the bad amendment was a code bug, the fix ships as a superseding
  amendment (path c) or as an emergency release that operators upgrade
  to (path b) — either way through the same vote/hold machinery, so
  start the vote early.
- Revisit the veto list: any amendment vetoed during the incident
  stays vetoed in `wallet.db` until explicitly un-vetoed with the
  `feature` RPC (`vetoed: false`).
