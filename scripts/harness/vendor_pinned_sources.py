#!/usr/bin/env python3
"""Vendor pinned postfiatd sources and verify each blob against the GitHub API.

Reads files from the pinned local checkout, copies them verbatim into
evidence/pinned-sources/, and for each file checks the GitHub API blob
(GET /repos/postfiatorg/postfiatd/git/blobs/<blob-sha>) returns the same
size. Writes evidence/pinned-tree-manifest.json and
evidence/pinned-tree-paths.txt. Stdlib only. Run from the pack root.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request

PIN = "0085a1ff885d6a446369cf73a4430f75af22be55"
REPO = "postfiatorg/postfiatd"
SRC = os.path.expanduser("~/workspace/postfiatd-pin-0085a1f")
PACK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEST = os.path.join(PACK, "evidence", "pinned-sources")

FILES = [
    # Core amendment machinery (RESEARCH.md section 0, 14 files).
    "src/xrpld/app/misc/detail/AmendmentTable.cpp",
    "src/xrpld/app/misc/AmendmentTable.h",
    "src/libxrpl/protocol/Feature.cpp",
    "include/xrpl/protocol/detail/features.macro",
    "include/xrpl/protocol/SystemParameters.h",
    "src/xrpld/rpc/handlers/Stop.cpp",
    "src/xrpld/rpc/handlers/Feature1.cpp",
    "src/xrpld/app/consensus/RCLConsensus.cpp",
    "src/xrpld/app/misc/NetworkOPs.cpp",
    "src/xrpld/app/ledger/detail/LedgerMaster.cpp",
    "src/xrpld/app/tx/detail/Change.cpp",
    "src/xrpld/core/ConfigSections.h",
    "src/xrpld/app/main/Application.cpp",
    "src/libxrpl/ledger/View.cpp",
    # Drill-subject gating and supporting evidence.
    "src/xrpld/app/misc/ValidatorVoteTracker.cpp",
    "src/xrpld/app/misc/ValidatorVoteTracker.h",
    "src/xrpld/app/consensus/RCLValidations.cpp",
    "src/xrpld/app/ledger/Ledger.h",
    "src/xrpld/rpc/handlers/LedgerAccept.cpp",
    "src/xrpld/app/rdb/detail/Wallet.cpp",
    "src/xrpld/app/rdb/Wallet.h",
    "include/xrpl/protocol/Feature.h",
    "src/xrpld/core/detail/Config.cpp",
    "src/xrpld/app/main/Main.cpp",
    "src/xrpld/rpc/detail/Handler.cpp",
    "src/xrpld/app/ledger/OrderBookDB.cpp",
    # Guides and build instructions.
    "docs/AmendmentDevelopment.md",
    "BUILD.md",
]


def git_blob_sha(data: bytes) -> str:
    header = ("blob %d\0" % len(data)).encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def api_blob_size(blob_sha: str) -> int:
    url = "https://api.github.com/repos/%s/git/blobs/%s" % (REPO, blob_sha)
    req = urllib.request.Request(url, headers={"User-Agent": "amendment-pack-vendor"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    return int(payload["size"])


def main() -> int:
    head = subprocess.run(
        ["git", "-C", SRC, "rev-parse", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert head == PIN, "checkout HEAD %s != pin %s" % (head, PIN)
    print("pinned checkout HEAD: %s" % head)

    manifest = {"pin": PIN, "repo": "https://github.com/%s" % REPO, "files": []}
    mismatches = 0
    for rel in FILES:
        src_path = os.path.join(SRC, rel)
        with open(src_path, "rb") as fh:
            data = fh.read()
        blob_sha = git_blob_sha(data)
        sha256 = hashlib.sha256(data).hexdigest()
        dest_path = os.path.join(DEST, rel)
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        shutil.copyfile(src_path, dest_path)
        api_size = api_blob_size(blob_sha)
        ok = api_size == len(data)
        if not ok:
            mismatches += 1
        print("%-55s size=%7d api_size=%7d blob=%s sha256=%s %s"
              % (rel, len(data), api_size, blob_sha, sha256,
                 "OK" if ok else "MISMATCH"))
        manifest["files"].append({
            "path": rel,
            "size": len(data),
            "api_blob_size": api_size,
            "blob_sha1": blob_sha,
            "sha256": sha256,
            "api_match": ok,
        })

    manifest_path = os.path.join(PACK, "evidence", "pinned-tree-manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")
    print("manifest: %s (%d files, %d mismatches)"
          % (manifest_path, len(FILES), mismatches))

    paths = subprocess.run(
        ["git", "-C", SRC, "ls-tree", "-r", "--name-only", "HEAD"],
        capture_output=True, text=True, check=True,
    ).stdout
    paths_path = os.path.join(PACK, "evidence", "pinned-tree-paths.txt")
    with open(paths_path, "w", encoding="utf-8") as fh:
        fh.write(paths)
    print("tree paths: %s (%d paths)"
          % (paths_path, len(paths.strip().splitlines())))
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
