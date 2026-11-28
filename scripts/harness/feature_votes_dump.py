#!/usr/bin/env python3
"""Dump the FeatureVotes table from a postfiatd wallet.db for audit.

After the first start, the [amendments] / [veto_amendments] config sections
are ignored in favour of this table (AmendmentTable.cpp:587-627), so the
table — not the config — is the effective record of the node's amendment
votes. The feature RPC is the effective control (Feature1.cpp).

Reads a COPY of wallet.db (never the live file) and prints every row as
JSON: amendment id, name, vote (0 = up, 1 = down, -1 = obsolete;
Wallet.h:150). Stdlib only.

Usage:
  python3 scripts/harness/feature_votes_dump.py /path/to/db/wallet.db
  python3 scripts/harness/feature_votes_dump.py /path/to/db/   (finds wallet.db)
"""
import json
import os
import shutil
import sqlite3
import sys
import tempfile


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    target = sys.argv[1]
    wallet = target if target.endswith("wallet.db") else os.path.join(target, "wallet.db")
    if not os.path.exists(wallet):
        print("wallet.db not found: %s" % wallet, file=sys.stderr)
        return 1
    tmp = os.path.join(tempfile.gettempdir(), "wallet-copy-%d.db" % os.getpid())
    shutil.copyfile(wallet, tmp)
    try:
        con = sqlite3.connect("file:%s?mode=ro" % tmp, uri=True)
        try:
            rows = con.execute(
                "SELECT AmendmentHash, AmendmentName, Veto FROM FeatureVotes ORDER BY AmendmentName"
            ).fetchall()
        except sqlite3.Error:
            rows = []
            print("FeatureVotes table absent (no votes persisted yet)",
                  file=sys.stderr)
        con.close()
    finally:
        os.remove(tmp)
    print(json.dumps(
        {"wallet_db": wallet,
         "rows": [{"amendment": r[0], "name": r[1],
                   "vote": r[2],
                   "vote_meaning": {0: "up", 1: "down", -1: "obsolete"}.get(r[2], "?")}
                  for r in rows]},
        indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
