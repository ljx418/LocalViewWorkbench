# R1 actual entry: persistent user data and disposable run files

Status: architecture proposal for the current save/reopen objective; source execution is NOT authorized by this document. Await the ongoing concentrated review and issue one consolidated implementation disposition. The original frozen packet and failed evidence remain unchanged.

Evidence: current START_LVW.cmd assigns random %TEMP%/lvw-user-* to RUN_ROOT, passes its WSL path as LVW_DATA_ROOT, and recursively removes RUN_ROOT after exit. The accepted two-generation browser case reused one private data root directly, so it does not prove the supported double-click entry survives exit. This is a dependency of the existing objective, not a new V1 feature or M1/V2 scope.

Minimum design:

- Keep the existing LVW.exe/shortcut -> START_LVW.cmd -> WSL/FastAPI entry. No new desktop shell, dependencies, provider changes, cloud, model download or user command setup.
- Separate stable user data (SQLite plus referenced controlled media) from random run-owned scratch and provider/action logs. A normal launch must select the same per-user LVW data location on every restart. Exiting must never recursively remove that stable root or its media. Merely preserving SQLite while deleting referenced upload copies is insufficient.
- Prefer a conventional per-user LocalAppData LVW directory, resolved without permanent environment/registry changes. Provide an explicit trusted launcher-level override for isolated acceptance, with ASCII/CRLF batch preservation and correct quoting for spaces/non-ASCII locations. Fail closed if required data-root conversion or creation fails; never silently switch to an ephemeral root and claim saved.
- Keep all test launches in fresh bounded non-private roots. Do not scan/read/migrate an existing user DB, guess an old random run directory or claim recovery of files already removed by older versions. Existing user databases and untracked workspace data are protected.
- Run-owned cleanup remains limited to that invocation's scratch; stable data is not a cleanup target. Backend/resource cleanup retains the current owned-process rules and may not erase saved documents or media.
- Preserve launcher build-identity checks, loopback/port policy, no visible browser automation, and manual operation while the model is unavailable. The persistent-data change must not weaken provider endpoint rules.
- Update launcher documentation to explain actual data retention and backup scope. Do not promise full job persistence, asset-library semantics, complete R1/V1 acceptance or release.

Implementation extension, to freeze after review: START_LVW.cmd and launcher/README.md, plus a narrowly justified configuration seam only if existing settings cannot separate stable data and scratch. No executable rebuild when the existing executable already delegates to the script. All other review fixes stay in their named owners; changes to public contracts need separate root disposition.

Bounded verification proposal: exercise the actual native Windows batch entry with no visible browser and isolated stable/scratch override, create/save through public API/UI, terminate only the invocation-owned service with PID/birth evidence, repeat launch with the same stable root, and prove server-list/revision/media identity survives. Verify scratch cleanup does not delete stable DB/upload references and startup failure also preserves existing stable data. Use the existing supervisor/native ownership machinery, not a new Harness. Freeze exact candidate, script bytes, paths, ports, processes, Windows command and maximum two generations before execution. Static batch text checks alone are insufficient. Do not rerun the closed RC GPU matrix or unchanged type/unit/build tests solely for this entry change.

This addendum cannot be counted as implementation or test PASS. Human readiness remains pending until the actual supported entry and complete-path independent review are resolved.
