# Runbook: detect a bad amendment

Stage 1 of the staged detect / halt / recover sequence. For an operator
who suspects an amendment is bad — a bug in the newly enabled code, a
vulnerability disclosed after activation, or a vote that should never
have passed.

All file:line citations are pinned to commit
`0085a1ff885d6a446369cf73a4430f75af22be55`.

## What "bad" means here

- The amendment is in the ledger `Majorities` list (majority recorded,
  hold running) but not yet enabled — the emergency window is open.
- The amendment is already enabled — the window is closed; detection
  still matters (see the recover runbook), but no stop lever remains.
- The amendment reached majority and this build does not support it —
  the node will block itself when it activates (see below).

## Step 1 — list amendments and majorities

```
# feature RPC, no params (admin): supported / enabled / vetoed / vote
# counts per amendment; majority timestamps are attached from the
# validated ledger.
curl -s -X POST http://127.0.0.1:5005/ -d \
  '{"method":"feature","params":[{}]}'
```

Read the reply for the suspect amendment:

- `supported: false` — this build has no code for it.
- `enabled: true` — already active; the stop window is closed.
- `majority: <unix seconds>` — majority recorded at that close time;
  activation follows at the next flag ledger after
  `majority + amendment_majority_time` (default 2 weeks, minimum
  15 minutes; `SystemParameters.h:88`, `Config.cpp:872-899`).

Cross-check against the ledger `Amendments` object directly
(`ledger_entry`, index
`7db0788c020f02780a673dc74757f23823fa3014c1866e72cc4cd8b226cd6ef4`):
the `Majorities` array lists each amendment with its `CloseTime`;
the `Amendments` array lists what is already enabled
(`View.cpp:1000-1037`).

## Step 2 — read the server warnings

```
curl -s -X POST http://127.0.0.1:5005/ -d \
  '{"method":"server_info","params":[{}]}'
```

- `amendment_blocked: true` — a validated ledger enabled an amendment
  this build does not support. The node has dropped to `CONNECTED`
  mode and stopped validating (`LedgerMaster.cpp:311-317`,
  `NetworkOPs.cpp:1830-1845`). It still serves RPC and ledger data.
- Warnings `warnRPC_AMENDMENT_BLOCKED` and
  `warnRPC_UNSUPPORTED_MAJORITY` (admin only) carry `expected_date`:
  the time an unsupported majority is expected to activate
  (`NetworkOPs.cpp:2647-2673`, `AmendmentTable.cpp:806-811,988`).

## Step 3 — check the node's own vote

The same `feature` reply shows `vetoed` for the amendment. If the
node is voting for it and should not be, veto immediately — the halt
runbook's step 1. But first confirm the vote is actually recorded in
`wallet.db`, because that is the durable record:

```
python3 scripts/harness/feature_votes_dump.py /path/to/db/
```

`Vote 0` is up, `1` is down, `-1` is obsolete (`Wallet.h:150`).
After the first start, `[amendments]` / `[veto_amendments]` in the
config are ignored in favour of this table
(`AmendmentTable.cpp:587-627`) — editing the config and restarting
does nothing. The `feature` RPC is the effective control.

## Step 4 — judge the window

Compute the remaining hold:

```
remaining = majority_close_time + amendment_majority_time - now
```

- `remaining > 0` and the amendment is not yet enabled: the veto lever
  is still available. Go to the halt runbook now — every minute of
  delay is hold time burned.
- `remaining <= 0` or `enabled: true`: the amendment will activate
  (or already has) at the next flag ledger. Vetoing now changes
  nothing for this amendment. Go to the recover runbook.
- The amendment is unsupported by this build and has a majority:
  plan the upgrade (recover runbook, path b). The node will block
  itself at activation; that is local self-protection, not a network
  circuit breaker — it does nothing to stop the amendment on the
  network.

## What detection cannot do

- There is no alert, webhook or log line that says "bad amendment".
  Detection is polling `feature` / `server_info` / the `Amendments`
  object. The 24-hour trusted-vote cache (`AmendmentTable.cpp:172-174`)
  means a validator that went silent can still appear to support an
  amendment for up to a day after it stopped.
- A single node cannot tell whether the network as a whole has a
  majority — it only sees the votes of validators it trusts.
