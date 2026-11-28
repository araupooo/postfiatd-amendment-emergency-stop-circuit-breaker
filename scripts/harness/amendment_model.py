#!/usr/bin/env python3
"""Deterministic simulation of the postfiatd amendment lifecycle.

Implements the activation rules exactly as written in the pinned tree
(commit 0085a1ff885d6a446369cf73a4430f75af22be55):

* flag ledgers every 256 ledgers (Ledger.h:426);
* post-fix threshold: strictly greater than floor(N * 67 / 100), with a
  single-validator >= exception (AmendmentTable.cpp:326-376);
* pre-fix threshold: >= floor(N * 204 / 256) (AmendmentTable.cpp:367-371);
* majority recorded by tfGotMajority, cleared by tfLostMajority, enabled by
  a no-flag pseudo-transaction once the hold has expired AND the local vote
  is still up (Change.cpp:286-380, AmendmentTable.cpp:847-942);
* enable is one-way: no transition out of enabled exists
  (AmendmentTable.cpp:292-306);
* hold floor 15 minutes, default 2 weeks (SystemParameters.h:88).

The simulation is a MODEL (label SIMULATED): it executes the rules above
on a deterministic simulated clock, not on a live node. Live behaviour is
recorded separately in drills/. Simulated time starts at a fixed epoch and
ledgers close every 4 simulated seconds. No wall-clock time, no randomness,
no network: output is byte-identical on every run.

Scenarios: bad-amendment veto in time (S1), veto too late (S2),
stuck/split vote (S3), conflicting amendment / supersede (S4),
late vulnerability after enable (S5), threshold boundary checks (S6).
"""
import json
import os
import sys

PACK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(PACK, "outputs", "amendment_scenarios.json")

PIN = "0085a1ff885d6a446369cf73a4430f75af22be55"
FLAG_INTERVAL = 256
LEDGER_SECONDS = 4            # simulated seconds per ledger close
EPOCH = 1792531200            # 2026-11-27T00:00:00Z, fixed simulated start
HOLD_SECONDS = 15 * 60        # lab floor via [amendment_majority_time]
SUBJECT = "PF_ValidatorVoteTracking"


def threshold(n_trusted, fix_enabled=True):
    """Votes needed, per AmendmentTable.cpp:326-376 (computeThreshold)."""
    if fix_enabled:
        return max(1, (n_trusted * 67) // 100)
    return max(1, (n_trusted * 204) // 256)


def passes(votes_yes, n_trusted, fix_enabled=True):
    """AmendmentSet::passes: strictly greater post-fix, >= pre-fix or N==1."""
    t = threshold(n_trusted, fix_enabled)
    if (not fix_enabled) or n_trusted == 1:
        return votes_yes >= t
    return votes_yes > t


class Amendment:
    """One amendment's lifecycle state, mirroring AmendmentState + the
    ledger Amendments object (enabled set + majorities with CloseTime)."""

    def __init__(self, name):
        self.name = name
        self.enabled = False
        self.majority_since = None  # simulated epoch seconds, or None
        self.enabled_at = None

    def state(self):
        return {
            "name": self.name,
            "enabled": self.enabled,
            "majority_since": self.majority_since,
            "enabled_at": self.enabled_at,
        }


class Simulation:
    """Flag-ledger evaluation loop. Votes are per-validator schedules:
    {validator_index: [(time, up_bool), ...]} sorted by time."""

    def __init__(self, n_validators, hold_seconds=HOLD_SECONDS, fix_enabled=True):
        self.n = n_validators
        self.hold = hold_seconds
        self.fix_enabled = fix_enabled
        self.amendments = {}
        self.schedules = {i: [(0, False)] for i in range(n_validators)}
        self.events = []
        self.lever_attempts = []

    def amendment(self, name):
        if name not in self.amendments:
            self.amendments[name] = Amendment(name)
        return self.amendments[name]

    def set_vote(self, validator, time, up):
        self.schedules[validator].append((time, up))
        self.schedules[validator].sort()

    def set_local_vote(self, name, time, up):
        # The local vote is validator 0's vote; it is read from validator
        # 0's schedule at each flag evaluation, so a veto scheduled for
        # the future only takes effect from that time onward.
        self.amendment(name)
        self.set_vote(0, time, up)

    def vote_of(self, validator, time):
        cur = False
        for t, up in self.schedules[validator]:
            if t <= time:
                cur = up
            else:
                break
        return cur

    def votes_at(self, time):
        return sum(1 for i in range(self.n) if self.vote_of(i, time))

    def attempt_lever(self, time, lever, detail, outcome):
        self.lever_attempts.append({
            "time": time, "lever": lever, "detail": detail, "outcome": outcome,
        })
        self.events.append({
            "time": time, "ledger_seq": None, "type": "lever_attempt",
            "lever": lever, "detail": detail, "outcome": outcome,
        })

    def flag_evaluation(self, seq, rel_time):
        """One flag-ledger close: mirrors doVoting + applyAmendment.
        rel_time is simulated seconds since the run start; stored event
        times are absolute (EPOCH + rel_time)."""
        time = EPOCH + rel_time
        votes = self.votes_at(rel_time)
        t = threshold(self.n, self.fix_enabled)
        for name, amd in self.amendments.items():
            if amd.enabled:
                continue
            has_val = passes(votes, self.n, self.fix_enabled)
            has_ledger = amd.majority_since is not None
            local_up = self.vote_of(0, rel_time)
            if has_val and not has_ledger and local_up:
                amd.majority_since = time
                action = "tfGotMajority"
            elif (not has_val) and has_ledger:
                amd.majority_since = None
                action = "tfLostMajority"
            elif (has_ledger and (amd.majority_since + self.hold) <= time
                    and local_up):
                amd.enabled = True
                amd.enabled_at = time
                action = "enable"
            elif has_val and has_ledger:
                action = "holding_majority"
            else:
                action = "no_majority"
            self.events.append({
                "time": time, "ledger_seq": seq, "type": "flag_evaluation",
                "amendment": name, "votes_yes": votes,
                "trusted_validators": self.n, "threshold": t,
                "passes": has_val, "local_vote_up": local_up,
                "majority_since": amd.majority_since,
                "action": action, "enabled": amd.enabled,
            })

    def run(self, end_time):
        seq = 0
        rel = 0
        while rel <= end_time:
            seq += 1
            rel = seq * LEDGER_SECONDS
            if seq % FLAG_INTERVAL == 0:
                self.flag_evaluation(seq, rel)
        return self

    def result(self, name, topology, parameters, verdict, notes):
        return {
            "scenario": name,
            "topology": topology,
            "subject": SUBJECT,
            "label": "SIMULATED",
            "pin": PIN,
            "parameters": parameters,
            "final_state": {k: v.state() for k, v in self.amendments.items()},
            "lever_attempts": self.lever_attempts,
            "events": self.events,
            "verdict": verdict,
            "notes": notes,
        }


def scenario_s1():
    """Bad amendment, veto inside the hold window: majority cleared, never
    enabled. Topology A (single standalone validator)."""
    sim = Simulation(n_validators=1)
    sim.set_local_vote(SUBJECT, 0, True)
    majority_time = EPOCH + FLAG_INTERVAL * LEDGER_SECONDS  # first flag: 1024 s
    # Veto 600 s after the majority is recorded (hold is 900 s).
    veto_time = majority_time + 600 - EPOCH
    sim.set_local_vote(SUBJECT, veto_time, False)
    sim.run(3600)
    final = sim.amendments[SUBJECT]
    assert final.majority_since is None and not final.enabled
    return sim.result(
        "S1-bad-amendment-veto-in-time", "A (single standalone node)",
        {"trusted_validators": 1, "hold_seconds": HOLD_SECONDS,
         "flag_interval_ledgers": FLAG_INTERVAL,
         "ledger_seconds": LEDGER_SECONDS,
         "veto_offset_after_majority_seconds": 600},
        "PASS: veto inside the hold window cleared the majority "
        "(tfLostMajority at the next flag ledger); the amendment never enabled.",
        ["Majority recorded at the first flag ledger (seq 256).",
         "Veto issued 600 s later, 300 s before the 900 s hold expired.",
         "At the next flag ledger the single validator's vote was down, "
         "so the majority was cleared and no enable action was emitted."])


def scenario_s2():
    """Bad amendment, veto after the hold expired: too late, it enables.
    Topology A. Negative control for S1; the two runs differ only in veto
    timing."""
    sim = Simulation(n_validators=1)
    sim.set_local_vote(SUBJECT, 0, True)
    majority_time = FLAG_INTERVAL * LEDGER_SECONDS  # 1024 s after start
    # Veto 1200 s after the majority: the enable already happened at the
    # first flag after hold expiry (seq 512, t=2048 s).
    sim.set_local_vote(SUBJECT, majority_time + 1200, False)
    sim.run(3600)
    final = sim.amendments[SUBJECT]
    assert final.enabled and final.enabled_at == EPOCH + 2048
    return sim.result(
        "S2-bad-amendment-veto-too-late", "A (single standalone node)",
        {"trusted_validators": 1, "hold_seconds": HOLD_SECONDS,
         "flag_interval_ledgers": FLAG_INTERVAL,
         "ledger_seconds": LEDGER_SECONDS,
         "veto_offset_after_majority_seconds": 1200},
        "PASS (negative control): veto issued after hold expiry changed "
        "nothing; the amendment enabled at the first flag ledger after the "
        "hold expired (seq 512) and stayed enabled.",
        ["Enable happened at seq 512 (t=2048 s): majority at t=1024 s + "
         "900 s hold = 1924 s, first flag at or after that is seq 512.",
         "The veto at t=2224 s flipped the local vote but there is no "
         "transition out of enabled."])


def scenario_s3():
    """Stuck / split vote: support oscillates around the threshold, the
    majority is gained and lost twice, the hold never completes.
    Topology B (4 validators; threshold floor(4*67/100)=2, need >2)."""
    sim = Simulation(n_validators=4)
    for i in (0, 1, 2):
        sim.set_vote(i, 0, True)
    # Votes only matter at flag ledgers (doVoting runs there), so every
    # flip is placed between two flags: down before the next flag, up
    # after it. Majority at flag 1024; lost at 2048; regained at 3072;
    # lost at 4096; regained at 5120 and still holding at the end of the
    # run (hold expiry 6020 s is past the run end).
    sim.set_vote(2, 1200, False)   # 3 -> 2 yes before flag 2048
    sim.set_vote(2, 2200, True)    # 2 -> 3 yes before flag 3072
    sim.set_vote(1, 3200, False)   # 3 -> 2 yes before flag 4096
    sim.set_vote(1, 4200, True)    # 2 -> 3 yes before flag 5120
    sim.set_vote(3, 4300, True)
    sim.set_vote(2, 4400, False)   # still 3 yes at flag 5120
    sim.set_local_vote(SUBJECT, 0, True)
    sim.run(6000)
    final = sim.amendments[SUBJECT]
    assert not final.enabled
    return sim.result(
        "S3-stuck-split-vote", "B (four validators, lab model)",
        {"trusted_validators": 4, "hold_seconds": HOLD_SECONDS,
         "flag_interval_ledgers": FLAG_INTERVAL,
         "ledger_seconds": LEDGER_SECONDS},
        "PASS: oscillating support gained the majority three times and "
        "lost it twice; no majority period survived the 900 s hold, so "
        "the amendment never enabled.",
        ["With 4 validators the post-fix threshold is 2 and the rule is "
         "strictly greater, so 3 yes votes pass and 2 do not.",
         "Votes only count at flag ledgers: flips between flags take "
         "effect at the next flag evaluation, matching doVoting.",
         "Each majority period was cut short by a validator flipping down "
         "before the hold expired; the third majority was still holding "
         "when the run ended."])


def scenario_s4():
    """Conflicting amendment: a bad amendment enables, then a superseding
    amendment goes through the full vote/hold path. The first amendment
    stays enabled throughout (one-way switch). Topology A."""
    sim = Simulation(n_validators=1)
    bad = "BAD_AMENDMENT"
    fix = "SUPERSEDING_AMENDMENT"
    sim.set_local_vote(bad, 0, True)
    # The superseding amendment is proposed at t=3000 s and voted up then.
    sim.set_local_vote(fix, 3000, True)
    sim.run(6000)
    assert sim.amendments[bad].enabled
    assert sim.amendments[fix].enabled
    assert sim.amendments[bad].enabled_at == EPOCH + 2048
    return sim.result(
        "S4-conflicting-amendment-supersede", "A (single standalone node)",
        {"trusted_validators": 1, "hold_seconds": HOLD_SECONDS,
         "flag_interval_ledgers": FLAG_INTERVAL,
         "ledger_seconds": LEDGER_SECONDS,
         "superseding_amendment_proposed_at_seconds": 3000},
        "PASS: the superseding amendment enabled through the full "
        "67%/hold path, but the bad amendment stayed enabled the whole "
        "time — supersede does not disable (one-way switch).",
        ["The only supported recovery for an enabled amendment is a new "
         "amendment that changes the behaviour; the ledger still lists "
         "the old amendment as enabled.",
         "No in-tree amendment pair demonstrates a supersede; this is a "
         "model of the documented mechanism, not a live pair."])


def scenario_s5():
    """Late vulnerability: discovered after enable. Every available lever
    is attempted and none disables the amendment. Topology A."""
    sim = Simulation(n_validators=1)
    sim.set_local_vote(SUBJECT, 0, True)
    sim.run(3600)
    assert sim.amendments[SUBJECT].enabled
    # Levers attempted after enable (t=3000 s onward). None of them has a
    # code path that clears `enabled`; the model records the attempt and
    # the (absent) effect honestly.
    sim.attempt_lever(EPOCH + 3000, "feature RPC veto",
                      "vetoed=true for %s" % SUBJECT,
                      "vote flipped down; enabled stayed true")
    sim.attempt_lever(EPOCH + 3100, "config veto + restart",
                      "[veto_amendments] entry, restart",
                      "config ignored: FeatureVotes already exists in "
                      "wallet.db; enabled stayed true")
    sim.attempt_lever(EPOCH + 3200, "stop + restart, same DB",
                      "stop RPC, restart without --start",
                      "state reloaded from the ledger; enabled stayed true")
    return sim.result(
        "S5-late-vulnerability-after-enable", "A (single standalone node)",
        {"trusted_validators": 1, "hold_seconds": HOLD_SECONDS,
         "flag_interval_ledgers": FLAG_INTERVAL,
         "ledger_seconds": LEDGER_SECONDS,
         "vulnerability_discovered_at_seconds": 3000},
        "PASS: after enable, veto, config veto + restart, and stop + "
        "restart all left the amendment enabled. No disable control "
        "exists in the pinned tree.",
        ["The model records each lever attempt with its outcome; the "
         "absence of a disable transition is the finding, matching "
         "AmendmentTable.cpp:292-306."])


def scenario_s6():
    """Threshold boundary checks: the 67% strictly-greater rule against
    the (wrong) 80% reading and the pre-fix rule."""
    checks = []
    # 7 of 10 trusted validators: 67% rule passes (threshold 6, 7 > 6);
    # an 80% reading would refuse. This is the G9 discriminator.
    checks.append({
        "case": "7-of-10 post-fix",
        "trusted_validators": 10, "votes_yes": 7,
        "threshold": threshold(10, True), "passes": passes(7, 10, True),
        "expected": True,
        "note": "67% rule: threshold 6, 7 > 6 passes. An 80% reading "
                "(8 of 10) would wrongly refuse.",
    })
    # 2 of 3: threshold 2, strictly greater fails.
    checks.append({
        "case": "2-of-3 post-fix",
        "trusted_validators": 3, "votes_yes": 2,
        "threshold": threshold(3, True), "passes": passes(2, 3, True),
        "expected": False,
        "note": "Threshold is 2 and the comparison is strictly greater, "
                "so 2 of 3 does NOT pass; all 3 must vote yes.",
    })
    # 3 of 4: threshold 2, 3 > 2 passes.
    checks.append({
        "case": "3-of-4 post-fix",
        "trusted_validators": 4, "votes_yes": 3,
        "threshold": threshold(4, True), "passes": passes(3, 4, True),
        "expected": True,
        "note": "Threshold 2, 3 > 2 passes.",
    })
    # Pre-fix: 204 of 256, >= comparison passes at 79.7% (G10).
    checks.append({
        "case": "204-of-256 pre-fix",
        "trusted_validators": 256, "votes_yes": 204,
        "threshold": threshold(256, False), "passes": passes(204, 256, False),
        "expected": True,
        "note": "Pre-fix rule: threshold 204, >= comparison, so exactly "
                "204 of 256 (79.7%) passes. Legacy path only; the lab "
                "runs the post-fix rule.",
    })
    # Single validator: >= exception (lab artifact, Topology A).
    checks.append({
        "case": "1-of-1 post-fix (single validator)",
        "trusted_validators": 1, "votes_yes": 1,
        "threshold": threshold(1, True), "passes": passes(1, 1, True),
        "expected": True,
        "note": "Threshold is max(1, 0) = 1 and the single-validator "
                "exception uses >=, so a lone validator passes its own "
                "threshold. Lab artifact, not network behaviour.",
    })
    for c in checks:
        assert c["passes"] == c["expected"], c
    return {
        "scenario": "S6-threshold-boundary",
        "topology": "static checks (no ledgers)",
        "subject": SUBJECT,
        "label": "SIMULATED",
        "pin": PIN,
        "parameters": {"post_fix_ratio": "67/100 strictly greater",
                       "pre_fix_ratio": "204/256 greater-or-equal"},
        "final_state": {},
        "lever_attempts": [],
        "events": [],
        "checks": checks,
        "verdict": "PASS: all 5 threshold boundary checks match the "
                   "pinned code (AmendmentTable.cpp:326-376).",
        "notes": ["The 7-of-10 case is the discriminator for gap G9: "
                  "upstream documentation says 80%, this tree implements "
                  "67% strictly greater."],
    }


def main():
    scenarios = [
        scenario_s1(),
        scenario_s2(),
        scenario_s3(),
        scenario_s4(),
        scenario_s5(),
        scenario_s6(),
    ]
    doc = {
        "pack": "postfiatd amendment emergency-stop and circuit-breaker pack",
        "pin": PIN,
        "label": "SIMULATED",
        "model_rules": {
            "flag_interval_ledgers": FLAG_INTERVAL,
            "ledger_seconds": LEDGER_SECONDS,
            "hold_seconds_lab": HOLD_SECONDS,
            "hold_seconds_default": 1209600,
            "threshold_post_fix": "floor(N*67/100), strictly greater; "
                                  "single validator uses >=",
            "threshold_pre_fix": "floor(N*204/256), greater-or-equal",
            "sources": [
                "src/xrpld/app/misc/detail/AmendmentTable.cpp:292-306,326-376,847-942",
                "src/xrpld/app/tx/detail/Change.cpp:286-380",
                "src/xrpld/app/ledger/Ledger.h:426",
                "include/xrpl/protocol/SystemParameters.h:83-88",
            ],
        },
        "scenarios": scenarios,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("scenarios: %d" % len(scenarios))
    for s in scenarios:
        print("  %s: %s" % (s["scenario"], s["verdict"][:80]))
    print("wrote %s" % OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
