# Fresh-clone reproduction comparison

Reproduced from a fresh copy of the pack repository alone: the harness
was re-run in a temporary directory with no access to the original
outputs, no clone of any other repository, no Conan, and no package
manager. Pinned-source evidence is vendored in evidence/.

- Python: Python 3.12.3
- System: Linux 7.0.0-44-generic x86_64
- Fresh copy: temporary directory (removed after the run)
- Digest verification in fresh copy: PASS

| Output file | Committed SHA-256 | Reproduced SHA-256 | Result |
|---|---|---|---|
| amendment_scenarios.json | fc96218f789c0e262638066bed37da1a864a8042e05736b22861d36b32ebd04f | fc96218f789c0e262638066bed37da1a864a8042e05736b22861d36b32ebd04f | MATCH |
| inventory_check.json | 46dc1592ec6e13d36a6ad9878ec9af09ed85079736a2d11190aa5ee282262557 | 46dc1592ec6e13d36a6ad9878ec9af09ed85079736a2d11190aa5ee282262557 | MATCH |

Result: REPRODUCED. Every regenerated output is byte-identical to the committed output, and digest verification passes in the fresh copy.
