# R0 build-download byte ledger correction 02

State: `READY_FOR_INDEPENDENT_REVIEW`; no download child ACK has been issued.

## Correction to correction 01

The correction-01 independent review found that the first importer trusted mutable legacy receipt claims before pinning the receipt hash. Correction 02 imports only one historical receipt whose exact SHA-256 is embedded in the candidate and whose hash is also bound by its evidence index and independently accepted review receipt/report. The imported amount and artifact digest are pinned in code and checked against all three artifacts. No generic scanning/import of other self-reported receipts is allowed.

## Candidate files

- `tools/local_program_authority.py`
- `tools/test_build_download_authority.py`
- `tools/test_local_program_authority.py`

## Invariants

- The Complete03 parent authorization must remain active and hash-valid.
- The legacy FFmpeg archive import is pinned to the exact receipt, evidence-index, independent-review receipt, and review-report SHA-256 values already present in the repository. Any drift fails closed.
- New child reservations remain limited to R0, HTTPS official GitHub hosts, exact URL/artifact SHA/purpose/byte cap, one download, no models/services/full checkpoints, and the existing parent 2 GiB aggregate byte limit.
- Concurrent reservations use the existing Program02 SQLite `BEGIN IMMEDIATE` transaction. Active/unknown children retain the full reservation; settled children charge actual bytes.
- No live Program02 database was migrated or written. No ACK, download, or network operation was performed.

## Targeted verification

```text
python3 -B -m pytest tools/test_build_download_authority.py tools/test_local_program_authority.py -q -p no:cacheprovider
28 passed
git diff --check -- tools/local_program_authority.py tools/test_build_download_authority.py tools/test_local_program_authority.py
passed
```

Tests use temporary SQLite databases, synthetic pinned receipts, and tamper cases. They do not execute network, subprocess, model, GPU, media, product-runtime, or visible-browser actions. Independent review is required before creating any download child ACK.
