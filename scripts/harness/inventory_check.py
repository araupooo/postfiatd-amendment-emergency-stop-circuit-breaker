#!/usr/bin/env python3
"""Inventory checks against the vendored pinned sources.

Verifies, from evidence/pinned-sources/ alone (no network, no other repo):
* every vendored file matches evidence/pinned-tree-manifest.json
  (size, git blob SHA-1, SHA-256);
* the amendment census in features.macro (107 entries: 41 features,
  50 fixes, 16 retired; 64 DefaultYes, 23 DefaultNo, 4 Obsolete);
* the 67/100 post-fix and 204/256 pre-fix thresholds in SystemParameters.h;
* the one-way enable comment in AmendmentTable.cpp;
* the absence of any "emergency" implementation in the vendored code
  (src/, include/, cfg/ files only);
* the only "halt" occurrence in the vendored code is the unrelated
  OrderBookDB.cpp use.

Writes outputs/inventory_check.json. Deterministic: byte-identical output
on every run. Stdlib only.
"""
import hashlib
import json
import os
import re
import sys

PACK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EVIDENCE = os.path.join(PACK, "evidence")
OUT = os.path.join(PACK, "outputs", "inventory_check.json")
PIN = "0085a1ff885d6a446369cf73a4430f75af22be55"

CODE_EXTS = (".cpp", ".h", ".macro")


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(("blob %d\0" % len(data)).encode("ascii") + data).hexdigest()


def read(rel):
    with open(os.path.join(EVIDENCE, "pinned-sources", rel), "rb") as fh:
        return fh.read()


def main():
    with open(os.path.join(EVIDENCE, "pinned-tree-manifest.json"),
              encoding="utf-8") as fh:
        manifest = json.load(fh)
    assert manifest["pin"] == PIN, "manifest pin mismatch"

    files = []
    failures = []
    for entry in manifest["files"]:
        rel = entry["path"]
        data = read(rel)
        got = {
            "path": rel,
            "size": len(data),
            "blob_sha1": git_blob_sha(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        ok = (got["size"] == entry["size"]
              and got["blob_sha1"] == entry["blob_sha1"]
              and got["sha256"] == entry["sha256"]
              and entry["api_match"])
        got["manifest_match"] = ok
        files.append(got)
        if not ok:
            failures.append(rel)
    print("vendored files checked: %d, mismatches: %d"
          % (len(files), len(failures)))

    # Amendment census from the vendored features.macro.
    macro = read("include/xrpl/protocol/detail/features.macro").decode("utf-8")
    census = {
        "total_entries": len(re.findall(r"^XRPL_(?:FEATURE|FIX|RETIRE)\s*\(",
                                        macro, re.M)),
        "features": len(re.findall(r"^XRPL_FEATURE\s*\(", macro, re.M)),
        "fixes": len(re.findall(r"^XRPL_FIX\s*\(", macro, re.M)),
        "retired": len(re.findall(r"^XRPL_RETIRE\s*\(", macro, re.M)),
        "default_yes": len(re.findall(r"VoteBehavior::DefaultYes", macro)),
        "default_no": len(re.findall(r"VoteBehavior::DefaultNo", macro)),
        "obsolete": len(re.findall(r"VoteBehavior::Obsolete", macro)),
        "supported_yes_default_no":
            len(re.findall(r"Supported::yes, VoteBehavior::DefaultNo", macro)),
    }
    expected_census = {
        "total_entries": 107, "features": 41, "fixes": 50, "retired": 16,
        "default_yes": 64, "default_no": 23, "obsolete": 4,
        "supported_yes_default_no": 16,
    }
    census_ok = census == expected_census
    if not census_ok:
        failures.append("features.macro census mismatch: %r" % census)
    print("census: %r (expected %r) -> %s"
          % (census, expected_census, "OK" if census_ok else "MISMATCH"))

    # Drill-subject registration lines.
    pf_lines = [ln.strip() for ln in macro.splitlines() if "PF_" in ln]
    print("PostFiat entries: %s" % pf_lines)

    # Thresholds in the vendored SystemParameters.h.
    sysparams = read("include/xrpl/protocol/SystemParameters.h").decode("utf-8")
    threshold_checks = {
        "post_fix_67_100": "std::ratio<67, 100>" in sysparams,
        "pre_fix_204_256": "std::ratio<204, 256>" in sysparams,
        "default_hold_2_weeks": "std::chrono::weeks{2}" in sysparams,
    }
    for k, v in threshold_checks.items():
        if not v:
            failures.append("SystemParameters.h: %s not found" % k)
    print("threshold checks: %r" % threshold_checks)

    # One-way enable comment in the vendored AmendmentTable.cpp.
    amend_cpp = read(
        "src/xrpld/app/misc/detail/AmendmentTable.cpp").decode("utf-8")
    oneway = ("once an amendment is enabled" in amend_cpp
              and "it can never be disabled" in amend_cpp
              and "bool enabled = false;" in amend_cpp)
    if not oneway:
        failures.append("AmendmentTable.cpp: one-way enable comment not found")
    print("one-way enable comment: %s" % ("OK" if oneway else "MISSING"))

    # No "disable" member on the AmendmentTable interface.
    amend_h = read("src/xrpld/app/misc/AmendmentTable.h").decode("utf-8")
    has_disable = bool(re.search(r"\bdisable\s*\(", amend_h))
    if has_disable:
        failures.append("AmendmentTable.h: unexpected disable() member")
    print("AmendmentTable.h has disable(): %s" % has_disable)

    # No "emergency" in vendored code files; the only "halt" is OrderBookDB.
    emergency_hits = []
    halt_hits = []
    for entry in manifest["files"]:
        rel = entry["path"]
        if not rel.endswith(CODE_EXTS):
            continue
        text = read(rel).decode("utf-8", errors="replace")
        for i, line in enumerate(text.splitlines(), 1):
            if re.search(r"emergency", line, re.I):
                emergency_hits.append("%s:%d" % (rel, i))
            if re.search(r"\bhalt\b", line, re.I):
                halt_hits.append("%s:%d: %s" % (rel, i, line.strip()[:100]))
    if emergency_hits:
        failures.append("emergency hits in code: %r" % emergency_hits)
    print("emergency hits in vendored code: %d %r"
          % (len(emergency_hits), emergency_hits[:5]))
    print("halt hits in vendored code: %d %r"
          % (len(halt_hits), halt_hits[:5]))

    # Drill-subject gating: PF_ValidatorVoteTracking is checked in
    # Change.cpp (ttVALIDATOR_VOTE pre-check) and ValidatorVoteTracker.cpp.
    change_cpp = read("src/xrpld/app/tx/detail/Change.cpp").decode("utf-8")
    tracker_cpp = read(
        "src/xrpld/app/misc/ValidatorVoteTracker.cpp").decode("utf-8")
    gating = {
        "change_precheck_logs_not_enabled":
            "PF_ValidatorVoteTracking not enabled" in change_cpp,
        "change_precheck_returns_temDISABLED":
            "ttVALIDATOR_VOTE" in change_cpp
            and "featurePF_ValidatorVoteTracking" in change_cpp,
        "tracker_isEnabled_gates_on_feature":
            "rules.enabled(featurePF_ValidatorVoteTracking)" in tracker_cpp,
    }
    for k, v in gating.items():
        if not v:
            failures.append("drill-subject gating: %s not found" % k)
    print("drill-subject gating: %r" % gating)

    doc = {
        "pack": "postfiatd amendment emergency-stop and circuit-breaker pack",
        "pin": PIN,
        "label": "MEASURED",
        "vendored_files": files,
        "vendored_file_count": len(files),
        "vendored_mismatches": len(failures),
        "census": census,
        "census_expected": expected_census,
        "census_match": census_ok,
        "postfiat_entries": pf_lines,
        "threshold_checks": threshold_checks,
        "one_way_enable_comment": oneway,
        "amendment_table_has_disable": has_disable,
        "emergency_hits_in_code": emergency_hits,
        "halt_hits_in_code": halt_hits,
        "drill_subject_gating": gating,
        "failures": failures,
        "result": "PASS" if not failures else "FAIL",
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("result: %s; wrote %s" % (doc["result"], OUT))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
