# R0 build-download byte ledger correction 01

State: `READY_FOR_INDEPENDENT_REVIEW`; no download child ACK has been issued.

## Purpose

Enable the already approved, isolated build-only dependency acquisition path to reserve and settle bytes in the existing Program02 SQLite ledger. This is needed for the owner-selected R0 route C FFmpeg candidate. It does not increase the 2 GiB parent cap, authorize a new URL/artifact by itself, change product contracts, or pass R0/S3.

## Candidate files

- `tools/local_program_authority.py`
- `tools/test_build_download_authority.py`

## Invariants

- Download reservations are limited to active `AUTH-PROGRAM-V1-COMPLETE-03`, Stage R0, HTTPS official GitHub hosts, one artifact per child, and an exact URL/SHA-256/purpose/byte-cap binding.
- Legacy verified build-download receipts under `reports/` are imported once by receipt identity and hash before a new reservation. A changed previously imported receipt fails closed.
- Concurrent reservations use the existing SQLite `BEGIN IMMEDIATE` transaction. Active runs charge their full byte reservation; settled runs charge actual bytes; unknown transfers retain their reservation.
- A child must be bound before the download start can be consumed. A download start can be consumed once. The actual byte count and observed digest are settled separately from the child’s ordinary model/runtime settlement.
- Build-download children cannot also start product services, browsers, models, cloud calls, or full checkpoints.
- Existing model/runtime accounting, parent limits, fixed denominators, 19,047 MiB GPU threshold, and per-run ACK requirements are unchanged.
- No live Program02 database was migrated or written in this correction.

## Targeted verification

```text
python3 -B -m pytest tools/test_build_download_authority.py tools/test_local_program_authority.py -q -p no:cacheprovider
27 passed
git diff --check -- tools/local_program_authority.py tools/test_build_download_authority.py
passed
```

The tests use temporary SQLite databases and synthetic receipts. They do not execute network, subprocess, model, GPU, media, product-runtime, or visible-browser actions. Independent review is still required before any new child ACK or network operation.

## Known boundary

The implementation currently supports only the R0 GitHub-hosted FFmpeg candidate route. It is not a generic package-manager download framework. The reviewer must inspect migration behavior against the existing Program02 schema, receipt import/deduplication, concurrency, child binding, and unknown-terminal accounting. R0 candidate adoption and legal/redistribution review remain separate.
