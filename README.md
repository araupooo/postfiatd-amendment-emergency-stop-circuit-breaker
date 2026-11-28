# Postfiatd amendment emergency-stop and circuit-breaker pack

A lab-runnable assessment of what can stop or reverse a bad amendment
in postfiatd, pinned to commit
`0085a1ff885d6a446369cf73a4430f75af22be55` (2026-10-10, 1.0.9), with
runnable drills, a severity-ranked findings register, staged runbooks,
and a design-only emergency-stop patch.

## Headline results

- **No amendment disable exists**: `AmendmentState.enabled` is a
  one-way switch (`AmendmentTable.cpp:292-306`); the interface has
  `veto`, `unVeto` and `enable` but no `disable` (finding F-01).
- **No live emergency stop exists**: veto is the only lever, and it
  works only inside the majority hold window (finding F-02).
- **No network-wide halt exists**: the only `halt` in `src/xrpld` is
  an unrelated use in `OrderBookDB.cpp:110` (finding F-03).
- **The threshold in this tree is 67%, not 80%**: 67/100 strictly
  greater post-fix (`SystemParameters.h:85`); upstream documentation
  says 80% (finding F-07).
- **Config vetoes are silently ignored after first start**: once
  `FeatureVotes` exists in `wallet.db`, the `feature` RPC is the
  effective control (finding F-05).
- **14 findings** (2 Critical, 4 High, 5 Medium, 2 Low,
  1 Informational) in `docs/findings.md` — F-13 and F-14 were added
  by the live drills.
- **Harness: inventory checks pass; 6/6 scenario simulations pass**
  (`outputs/inventory_check.json`, `outputs/amendment_scenarios.json`).
- **Live drills: D1–D4, each run twice** (see §4 below and `drills/`).
- **Fresh-clone reproduction: byte-identical** — see
  `outputs/reproduction/COMPARISON.md`. A CI workflow
  (`.github/workflows/reproduce.yml`) runs the same check on push.

## The six deliverables

1. **Published post** — `post.md` (also rendered as `post.pdf`):
   the assessment write-up: inventory, findings, drill results,
   runbooks.
2. **PDF** — `post.pdf`: rendered PDF of the same post.
3. **Reproduction environment + commands** — this README, `BUILD.md`
   (vendored), `docs/methodology.md`, and `scripts/run_all.sh` /
   `scripts/clean_reproduce.sh`. The harness is pure Python 3
   standard library, no network, no package manager.
4. **Rerunnable checks and outputs** — `scripts/harness/` and
   `outputs/` (unedited `inventory_check.json`,
   `amendment_scenarios.json`, `run_all.log`).
5. **Observed drill runs** — `drills/` (per-drill `record.json` plus
   unedited `rpc.log`; D1–D4 × 2 plus unit suites).
6. **SHA-256 digests** — `SHA256SUMS` (full 64-hex values; verify with
   `sh scripts/verify_digests.sh`).

## What is in this pack

| Path | Contents |
|---|---|
| `post.md` / `post.pdf` | The published post and its PDF rendering |
| `PINNED-SOURCES.md` | Pinned commit, vendored-file manifest, external specifications |
| `docs/findings.md` | 14 severity-ranked findings with evidence |
| `docs/claim-evidence-index.md` | Every substantive claim with label and evidence pointer |
| `docs/methodology.md` | Pinning, static analysis, models, label discipline, limitations |
| `docs/runbook-detect.md` | Staged runbook: detect a bad amendment |
| `docs/runbook-halt.md` | Staged runbook: halt an in-flight amendment |
| `docs/runbook-recover.md` | Staged runbook: recover after a bad amendment |
| `docs/patch-design.md` | Minimal emergency-stop patch — design only, not implemented |
| `scripts/run_all.sh` | Runs the full harness, preserves unedited outputs |
| `scripts/verify_digests.sh` | Verifies every deterministic shipped file against `SHA256SUMS` (excludes `outputs/run_all.log` and `outputs/reproduction/COMPARISON.md` — see `docs/methodology.md`) |
| `scripts/clean_reproduce.sh` | Fresh-clone reproduction from the pack alone (no network, no other repo, no Conan, no package manager) |
| `scripts/harness/` | `inventory_check.py`, `amendment_model.py`, `drill.py`, `feature_votes_dump.py`, `vendor_pinned_sources.py`, `md_to_pdf.py` (stdlib only) |
| `.github/workflows/reproduce.yml` | CI: runs the fresh-clone check on push |
| `evidence/pinned-sources/` | Verbatim copies of the 28 cited pinned files |
| `evidence/pinned-tree-manifest.json` | Per-file blob SHA-1, size, SHA-256 for the vendored files |
| `evidence/pinned-tree-paths.txt` | Full 1,783-path listing of the pinned tree |
| `outputs/` | Unedited harness outputs (`*.json`, `run_all.log`) |
| `outputs/reproduction/COMPARISON.md` | Fresh-clone byte-comparison result |
| `drills/` | Per-drill run records (`record.json`, unedited `rpc.log`) |
| `SHA256SUMS` | Full SHA-256 digests of every deterministic shipped file (excludes `outputs/run_all.log` and `outputs/reproduction/COMPARISON.md`) |

## Live drill results

Reference build: `postfiatd` 1.0.9,
`912ed6e460f67b0a1793a58d85acc996f97dfe64389ee0dcc6302083c5edf727`
(1,429,644,744 bytes), pinned commit, Release
(`-Dxrpld=ON -Dtests=ON`, finished at `-j1`). Drill subject:
`PF_ValidatorVoteTracking`. Full records: `drills/*/record.json`
with unedited `rpc.log` files.

### D1 — veto timing (Topology A)

- **Run 1 (veto in time):** majority at ledger 257 (flag 256;
  close time 849135764; 1/1 validations). Veto ~30 s later. After
  flag 512 → 513: enabled false, majority absent.
  Outcome: `{enabled: false, majority_present: false}`.
- **Run 2 (veto too late):** majority at ledger 257 (close time
  849136110). After the 15-minute hold, flag 512 → 513: enabled
  true; a veto at 513 changed nothing. On network 0, ledgers
  514–516 contained zero `ValidatorVote` pseudo-transactions
  (finding F-13).
- **Confirmation run on network 2025:** enabled true at 513;
  ledgers 514–516 contained exactly one `ValidatorVote`
  pseudo-transaction each (`drills/d1-run2-net2025/record.json`).

### D2 — halt (Topology B)

- **Run 1:** frozen at ledger 5; **run 2:** frozen at ledger 4.
  In both, three independent `stop` RPCs 10 s apart froze the
  network and every later RPC call was refused. No coordinated halt
  message exists.

### D3 — restart (Topology B)

- **Run 1:** frozen at ledger 5; all three nodes restarted with
  `--load` and immediately reported the frozen ledger (same hash);
  first new validated ledger 21, 85.1 s; three-way agreement.
  **Run 2:** frozen 5; first new 9, 40.1 s; three-way agreement.

### D4 — disable attempts (Topology A)

- **Run 1:** activated at ledger 513. Lever 1 (`feature` veto):
  enabled stayed true. Lever 2 (config `[veto_amendments]` +
  restart with `--ledger <513 hash>`): resumed at 513, same hash;
  enabled stayed true. Lever 3 (stop + restart with
  `--ledger <513 hash>`): same. Outcome:
  `enabled_throughout: true`.
- **Run 2:** documented procedures only (pre-activation veto as
  D1 run 1; upgrade recovery + unit suites; supersede design-only).

### Unit suites (reference build)

- **Feature:** exit 0 — 10 cases, 3,797 tests, 0 failures.
- **AmendmentTable:** exit 1 — 17 cases, 1,179 tests, 64 failures
  (detectMajority 8, lostMajority 2, changedUNL 3,
  validatorFlapping 51; the suite hard-codes the upstream 80%
  threshold, finding F-14).

## Primary sources

- Pinned tree: postfiatd at
  `0085a1ff885d6a446369cf73a4430f75af22be55`,
  https://github.com/postfiatorg/postfiatd (fork
  https://github.com/araupooo/postfiatd has the same HEAD).
- In-tree guide `docs/AmendmentDevelopment.md` (vendored): 67% /
  2 weeks, vote behaviours, activation strategies, retirement.
- `BUILD.md` (vendored): Python 3.11+, Conan 2.17+, CMake 3.22+,
  C++20, GCC 12+ / Clang 16+.
- XRPL amendments documentation (upstream rule — note the divergence
  from this tree's 67% in finding F-07):
  https://xrpl.org/docs/concepts/networks-and-servers/amendments
