# Pinned sources

## Pinned commit

- Repository: https://github.com/postfiatorg/postfiatd
  (fork https://github.com/araupooo/postfiatd has the same HEAD)
- Commit: `0085a1ff885d6a446369cf73a4430f75af22be55`
- Message: Merge pull request #50 from postfiatorg/hotfix/upstream-hardening-1.0.9
  ("1.0.9: backport the upstream 3.4.1 payment engine overflow fix", 2026-10-10)
- Tree SHA: `78944f75f2156312289ee341e5d23a2fb34fba28`
  (verified against the GitHub API commit payload for both repositories)
- Parents (from the API; the local checkout is shallow):
  `a638f3b51157a3bf1648ce50d165abe09a7e65b2`,
  `254160efc5ba600fa89cd17ad7081636b2991a47`

A 38-hex string circulated with this assessment
(`0085a1ff885d6a446369cf73a4430f7d6e2b06`) is not a valid SHA-1 and
resolves nowhere (GitHub API returns 422, "No commit found for SHA").
Every finding in this pack is pinned to the 40-hex commit above, not to
that string. If a different commit was intended, the inventory must be
re-run against it.

## Vendored files

28 files, 743,374 bytes total, in `evidence/pinned-sources/` (verbatim
copies of the pinned tree). Each file was verified against the GitHub API
(`GET /repos/postfiatorg/postfiatd/git/blobs/<blob-sha>`): the API blob
size matches the local file size exactly for all 28 files, 0 mismatches.
Per-file blob SHA-1, size and SHA-256 are in
`evidence/pinned-tree-manifest.json`; `scripts/harness/inventory_check.py`
re-verifies all three values on every run.

| File | Size (bytes) | SHA-256 |
| --- | --- | --- |
| `src/xrpld/app/misc/detail/AmendmentTable.cpp` | 34890 | `17442288c19bbf1cf0da1a85e596e3add6218757ec91a22f353cd03e2edbaf33` |
| `src/xrpld/app/misc/AmendmentTable.h` | 6822 | `d894f30165ac115c5e3f5855ca9901ca01c8869fcf173ea455e7af9c0cd76260` |
| `src/libxrpl/protocol/Feature.cpp` | 14194 | `01adccf826614b489c1db5b091623c44f4981b4f94a6d404c108522d4bf54b7c` |
| `include/xrpl/protocol/detail/features.macro` | 10479 | `c564926fa081d8ef09f65976f66f8e712cecf58ee1c68e0abf58345eea00e772` |
| `include/xrpl/protocol/SystemParameters.h` | 3242 | `1ddb7af3e76708103ed5a43320fbeceeaa9b95ed06a436020790a12c55226fcc` |
| `src/xrpld/rpc/handlers/Stop.cpp` | 1393 | `626b18e93e421863c2af84252cfc2f2a8ac86359cabdc9d5da92a8321ce7d4da` |
| `src/xrpld/rpc/handlers/Feature1.cpp` | 3271 | `cade4cfd3b540a424fe51b9e6a5b05ff3619d0e17374f9001b602d510be8197a` |
| `src/xrpld/app/consensus/RCLConsensus.cpp` | 37567 | `72716393a820832d7fd6f6084f4ac9534fdc7ccf09c10f5aa8d2f129828a0cee` |
| `src/xrpld/app/misc/NetworkOPs.cpp` | 158487 | `00d9166875577d5e620b3954ec107b0ba81b3884f180463fbcff169a2304991d` |
| `src/xrpld/app/ledger/detail/LedgerMaster.cpp` | 70382 | `eff20a953d6b6fafe7ca44a2999a4c90c5ef62eea82e43baed8ba3e959da5ef1` |
| `src/xrpld/app/tx/detail/Change.cpp` | 25990 | `0adcc813ae9cf1d915d77e45b5e2c7e8f780b44a2daea91ef3a06f87706a0150` |
| `src/xrpld/core/ConfigSections.h` | 4258 | `61d6cc68ebdcf084745c34893bdd0e9c86973d709571aa58a10d1af12c359d38` |
| `src/xrpld/app/main/Application.cpp` | 68679 | `ce51509895eb4f27d42dd0d86fb49df0806301810867c383d4836405da2a7d65` |
| `src/libxrpl/ledger/View.cpp` | 123511 | `a2457d6e70129bf87e9b4fc27b96ba121302d3954609a9de7c496b22fe415b70` |
| `src/xrpld/app/misc/ValidatorVoteTracker.cpp` | 5752 | `a5d5b81928bf992ea3e7530c05a1552184e55989f7d47ec847a7eb3de1626e80` |
| `src/xrpld/app/misc/ValidatorVoteTracker.h` | 2555 | `95734e7ae9f1ed411df3f2821c112f625cc4d63a752a46e25f86adea60ff8c5c` |
| `src/xrpld/app/consensus/RCLValidations.cpp` | 9726 | `cf96cc049a4050d61926c57af4e5021845ee0e0553ff25daf66354f800ccbd32` |
| `src/xrpld/app/ledger/Ledger.h` | 12026 | `a774ae8608fab05260de0154918f34e65da6cef094f656c58f2fa1202bd89786` |
| `src/xrpld/rpc/handlers/LedgerAccept.cpp` | 1796 | `4ea6321530ff2dfd9c9e24268ad7677a302ced5afe7707f5b4444906cf582fc7` |
| `src/xrpld/app/rdb/detail/Wallet.cpp` | 10154 | `8cb7e91ff0b9d37ccdc72a0cf3c584e8041cb06a7a73f82b119cfba4157d96c2` |
| `src/xrpld/app/rdb/Wallet.h` | 6143 | `8e51fa879ef1bfedc043d45a196672c7463fe26a18b1ecf3674b915046022c78` |
| `include/xrpl/protocol/Feature.h` | 11016 | `df70bf427cfe58c41794cc95c87713d9ed70bbf185339ae3e8ebf1f496eb92ea` |
| `src/xrpld/core/detail/Config.cpp` | 43477 | `95c64fef64dd41bd505f7e1536cf03c4dfe733238a201d021109e079ca7cd639` |
| `src/xrpld/app/main/Main.cpp` | 27781 | `deff106f7437d4452d0bc32f8c6b78d4e8acc97bd73a77f58c5a1661fcfa535f` |
| `src/xrpld/rpc/detail/Handler.cpp` | 12056 | `fa498f7b2af8e346b89d21edd6b82298174b4faab1c54fb47d2b95214d8b38fb` |
| `src/xrpld/app/ledger/OrderBookDB.cpp` | 10571 | `710ef622f2a3057baa93c0ed032fc4c8b75bdfa26965753afa6b050a33100e86` |
| `docs/AmendmentDevelopment.md` | 4672 | `884f49382b7bb51ab5adb7433b7947e828caacb125c884e2e08f4af983fb524e` |
| `BUILD.md` | 22484 | `6c9295bed639dccdb7db2e7f5e641b526d454362889944619ab16f44cd319df6` |

Note: the table above shows truncated SHA-256 prefixes for readability.
The full 64-hex values are in `evidence/pinned-tree-manifest.json` and
in every unedited log; the truncated prefixes here are never used as
evidence on their own.

The full 1,783-path listing of the pinned tree is in
`evidence/pinned-tree-paths.txt` (`git ls-tree -r --name-only HEAD`).
The whole tree is not vendored — only the 28 files above.

## External specifications

- In-tree guide `docs/AmendmentDevelopment.md` (vendored): 67% / 2-week
  rule, vote behaviours, activation strategies, retirement.
- `BUILD.md` (vendored): Python 3.11+, Conan 2.17+, CMake 3.22+, C++20,
  GCC 12+ / Clang 16+.
- XRPL amendments documentation (upstream rule, more than 80% support
  for two weeks — note the divergence from this tree's 67% in finding
  F-07): https://xrpl.org/docs/concepts/networks-and-servers/amendments
- XRPL known amendments (live status reference):
  https://xrpl.org/resources/known-amendments
- Upstream `rippled` amendment implementation (the code this tree is
  derived from; thresholds and voting flow differ in this fork):
  https://github.com/ripple/rippled
