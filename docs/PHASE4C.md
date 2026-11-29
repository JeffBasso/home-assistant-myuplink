# myUplink development checkpoint

## Repository and immutable baseline

- Development fork: [JeffBasso/home-assistant-myuplink](https://github.com/JeffBasso/home-assistant-myuplink)
- Upstream: [jaroschek/home-assistant-myuplink](https://github.com/jaroschek/home-assistant-myuplink)
- Fork relationship and MIT license were verified through GitHub on 2026-11-28.
- Fork main points to upstream release tag 1.8.5, commit 490085d5d2c31765662e0ddd6394936898e35036.
- Candidate branch: `phase4-candidate`, based on `main`. Current tested candidate commit: `dfdea2279895dc48c0019511cf145bf6f4c1f6d2`. Keep `main` unchanged as the upstream 1.8.5 baseline.
- Do not rebase or force-push main; preserve it as the original upstream 1.8.5 baseline.

## Production separation

Production remains on the known-working, locally patched myUplink 1.8.5 and was not changed or restarted for this checkpoint. The config entry currently reports loaded. Preserve the integration's current 600-second poll interval, firmware enabled, notifications disabled, and the downstairs-only Smart Home Zones scope.

The staged Phase 4 component copies are on the Home Assistant host under custom_components/myuplink/*.phase4-candidate.bak. Staged tests and a portable validator are in packages/climatemaster_phase4_tests.py.staged and packages/climatemaster_phase4_validate.py.staged. These are read-only staging locations, not release files.

The public candidate contains no production-specific device identifiers. Smart Home Zones selection is local config-entry data. Automated fixtures use synthetic identifiers only. Production remains on the separately preserved known-working 1.8.5 patch set and was not changed.

## Development and tests

Home Assistant Core 2026.11.3 requires Python 3.14.2 or newer. The existing Windows exec_command and Node REPL runners failed before process start with helper_unknown_error: setup refresh had errors. Earlier checks also could not launch WSL or Docker through that execution service. This is an execution-service failure; no evidence indicates an application test failure.

GitHub Actions now provides the remote isolated runner. Workflow .github/workflows/phase4-validation.yaml pins Python 3.14.2, installs homeassistant==2026.11.3, compiles the integration and smoke-imports custom_components.myuplink.api. Run 46211676130 on commit 2935225261c0bda4686aa52a72a893ad11fe0144 passed all four steps. The initial run failed before dependency installation because setup-python pip caching requires a requirements.txt or pyproject.toml; removing cache: pip fixed the workflow.

That run validated the upstream 1.8.5 baseline, not the staged Phase 4 candidate. The regression suite is not yet in the fork and the workflow does not yet execute regression tests. No myUplink credentials or network calls are used.

The staged regression suite currently covers firmware cache cold/warm behavior and firmware revision invalidation; optional Smart Home Zones timeout isolation from points; expired authorization denied for commands; and quota waiting, lock release and cancellation.

It is incomplete for the full Phase 4C acceptance criteria. Add explicit subscription expiration/revocation, 401/429 handling, persistent API failure, partial refresh, request prioritization, concurrent command/refresh and unload/cancellation cases before considering the candidate validated.

The existing hassfest workflow passed for commit 2935225261c0bda4686aa52a72a893ad11fe0144. The existing HACS workflow failed because the fork has no valid repository topics and GitHub Issues are disabled. Those are fork metadata/settings failures, not integration test failures; no repository settings were changed.

## Checkpoint status

- Verified: fork access, upstream parent, MIT license, original 1.8.5 commit, development branch creation, current HA myUplink entry loaded, Python 3.14.2 setup on GitHub Actions, baseline compile/import success, and hassfest success. Latest baseline smoke workflow run 46211828668 passed on commit 7ce812c3475abb369a76a3085b18d8b4451f2116. HACS validation run 46211828727 failed on the existing fork topics/Issues configuration.
- Not yet implemented in the fork: production patch history, Phase 4 candidate source, sanitized regression fixtures, regression-test CI job, versioned candidate release.
- Not yet tested: local or remote Phase 4 candidate regression suite. The Windows execution service still fails before process start.
- Safety: no production file or setting changed; no Core restart; no equipment command issued.

## Installation, activation and rollback gate

Do not install or activate a candidate in production before the pre-activation checks pass and the owner approves production activation. Keep the existing HA backup files and known-working patched 1.8.5 intact. A candidate rollback must restore the exact pre-activation component backup and use a separately approved Core restart only if the integration requires it. Do not use a full Home Assistant restore to undo only an integration file change.
## Historical allowlist review — superseded by the candidate implementation

Read-only inspection of the staged candidate source found a production-specific set of five device identifiers in api.py. MyUplink.get_zones requests Smart Home Zones only when the global CONF_ENABLE_SMART_HOME_ZONE option is true and the device ID belongs to that set. The production IDs are not included in this repository.

The current candidate OptionsFlow has one global Smart Home Zones Boolean. It has no per-device selector. async_setup_entry stores its DataUpdateCoordinator on entry.runtime_data after initial refresh, and the MyUplink instance receives the ConfigEntry. This provides a local cached-data path for choices without introducing another cloud request.

Recommended review proposal: replace the source-code allowlist with a CONF_SMART_HOME_ZONE_DEVICE_IDS multi-select config-entry option. Populate selector choices from device records already present in entry.runtime_data; retain previously selected IDs as options when a device is temporarily missing. The global Smart Home Zones Boolean remains the master on/off switch. An empty selected list produces zero zone requests; the five supported downstairs devices must be selected explicitly after the feature is installed. Regular points, other device telemetry, polling cadence, credentials, and entity identifiers are unaffected.

This proposal keeps physical IDs in the local HA config entry, not in the public integration source, fixtures, logs, or CI. It changes the options UI and the initial migration behavior, so it requires owner design approval before implementation.

Required mocked regression cases if approved: schema empty default; selecting several synthetic devices requests zones only for those devices; global disable suppresses all zone requests; selected IDs remain represented while temporarily absent; newly discovered device choices use cached data; options reload preserves selection; telemetry remains available when optional zone data times out. Check that no options-flow path initiates a cloud refresh.

## Read-only HA and Phase 5 discovery evidence — 2026-11-29

ha_get_integration read the current myUplink entry without refreshing the coordinator. It reports loaded with a 600-second interval, Smart Home Mode enabled, global Smart Home Zones enabled, firmware retrieval enabled, and notifications disabled.

The same tool's read-only diagnostics request returned that diagnostics are unavailable for this entry. A direct file read confirms custom_components/myuplink/diagnostics.py is absent from the active production component. Therefore this HA path does not expose cached Smart Home Zones response arrays and cannot support a new equipment/zone discovery preview from that data.

The sanitized, read-only reporter remains staged at packages/climatemaster_zone_diagnostics.py.staged on the HA host; it has not been activated. No coordinator refresh, cloud request, component edit, restart, or equipment command was performed for this check. Existing registry and indexed-point evidence remains the only verified current association evidence; response-level zone IDs/names and parent relationships remain unverified.

Next Phase 5 evidence gate: after the Phase 4 candidate and regression suite pass, obtain approval for the planned controlled Core restart, activate the read-only reporter, and inspect only normal coordinator snapshots. Keep 600-second polling and preserve the current downstairs-only Smart Home Zones scope.

## Downstairs registry relationship preview — read only, 2026-11-29

The existing package climate definitions and equipment metadata agree on the five manually confirmed downstairs members: climate.climatemaster_basement_landing, climate.climatemaster_atrium, climate.climatemaster_family_room, climate.climatemaster_front_room, and climate.climatemaster_office.

Read-only entity/device registry lookups confirm five distinct native iGate device records, each assigned to the corresponding room area and all under the same myUplink config entry. The registry shows no parent/child device relationship among them. The native downstairs unit operating-mode sensor is attached to the same HA device record as the Basement Landing thermostat points. This shared point hosting does not establish an Equipment Model association or qualify any thermostat as a Parent Device; no master thermostat is defined.

Discovery preview (verified existing manual membership; not yet automatically provisioned): one downstairs geothermal group with the five climate entities listed above. The existing packages/climatemaster_equipment.yaml remains the authoritative membership source. HA registry relationships alone cannot reliably infer the group because all five devices lack parent/via links. Smart Home Zones response-level IDs/names and native parent equipment identifiers remain unverified because the active diagnostics platform is absent and no refresh was initiated.

Implementation implication: use an existing manually confirmed group as a seed or require an explicit selection when discovery cannot establish parentage. Do not infer equipment association from room areas, shared config-entry membership, or the fact that unit telemetry is hosted on the Basement Landing iGate. Keep upstairs excluded until its firmware upgrade and capability check.


## Candidate source review — pre-test audit — 2026-11-28

Read-only inspection of the staged candidate backups and test runner was performed after the prior checkpoint. The active Home Assistant component files remain the known-working copies; candidate files retain the `.phase4-candidate.bak` suffix. No source files, options, credentials, devices, or production runtime were changed.

The candidate separates a 15-second HTTP request timeout from a 180-second overall refresh timeout and reserves the final ten seconds for publication/cleanup. GET requests can be retried up to three times; retry delay considers `Retry-After` and `RateLimit-Reset`. Non-GET equipment writes are configured for one attempt. These are source-inspection findings only; behavior has not yet been proven by executed candidate tests.

Code-review issue to resolve before regression execution: `_update_subscription_metadata` propagates HTTP 401 but catches HTTP 403 as an optional metadata failure. The failed refresh does not invalidate an already cached subscription authorization record. In general, a command may therefore see an unexpired in-memory grant until the write itself is rejected when subscription checks are enabled. The currently loaded HA entry has `writable_without_subscription: true`, so its present parameter-write path bypasses subscription authorization; this specific stale-grant condition is not currently gating production writes. The next candidate revision must invalidate authorization on 401 and 403 from subscription metadata retrieval, and add mocked tests proving revocation cannot authorize a command when subscription authorization is enabled. This is a candidate correctness issue, not a verified production incident.

The staged test file currently has four test methods. They assert the 46-request cold-cache and 26-request warm-cache totals, firmware revision invalidation, zone-timeout isolation, expired-grant denial, and request-slot reserve/cancellation behavior. Those assertions are not yet executed and do not cover subscription 401/403 revocation, successful authorization revalidation, HTTP 429 retries and headers, persistent failures, partial telemetry failure, interactive priority under contention, or cancellation/unload through the coordinator. Passing the current four tests alone would not satisfy the approved Phase 4C regression scope.

Next safe implementation gate: resolve the public-fork device-ID representation review before publishing candidate source. Then fix the 403 invalidation issue, extend the offline suite to the missing cases, execute the candidate validator in GitHub Actions, and update both this checkpoint and the Home Assistant handoff. Production activation remains gated on all pre-activation checks and separate approval.


### Zone-write authorization audit

The staged API candidate has a second authorization gap: `Zone.update_zone_property` dispatches to `patch_zone_property`, but that method does not call the subscription authorization gate or recheck authorization immediately before the HTTP request. The parameter write method does both. When `writable_without_subscription` is false, zone writes therefore do not follow the intended subscription validation path. The candidate must route zone writes through the same fresh authorization check and dispatch-time preflight before it is eligible for release.

Required offline regression cases: expired or absent manage grant blocks a zone write without dispatch; a fresh manage grant permits it; 401/403 on subscription lookup clears the cached grant and blocks subsequent parameter and zone writes; a 401/403 command response invalidates the cache; with the live entry's `writable_without_subscription: true`, the established bypass behavior remains unchanged. These tests must assert whether the HTTP write was called, not only the raised exception. Source review only; no write call was sent to Home Assistant or equipment.


### Coordinator lifecycle review

Read-only inspection of staged `__init__.py` shows refreshes are performed through Home Assistant's `DataUpdateCoordinator`; setup awaits `async_config_entry_first_refresh`, and unload delegates to `async_unload_platforms` before unloading services. The candidate creates no separate polling task. This makes HA responsible for coordinator refresh cancellation, but source shape is not runtime proof: the current staged tests do not cancel an in-progress coordinator refresh or unload while a request is waiting on quota. Add offline lifecycle tests and verify cancellation propagates without publishing partial telemetry or leaving request waiters/locks behind.


## Home Assistant handoff reconciliation needed — 2026-11-28

A read-only reread of `packages/climatemaster_handoff.md` confirms it is stale relative to the verified fork. Its Phase 4C text still says the fork URL is unknown, says `JeffBasso/home-assistant-myuplink` returned 404, and describes fork access/CI as proposed rather than completed. Current verified state is the public fork `JeffBasso/home-assistant-myuplink`, development branch `phase4-candidate`, with baseline and checkpoint commits recorded in this repository. The handoff also predates the candidate authorization findings and the current live config-entry state.

The mandatory HA handoff has not been reconciled because connected HA tools expose Markdown read access under `packages/` but no Markdown write operation there; the raw file writer is restricted to other directories and the YAML writer accepts YAML configuration only. Do not treat this fork checkpoint as a substitute for updating the HA handoff. At the next available approved file-edit path, correct the stale fork/CI statements, add the verified authorization and lifecycle findings, and include the current fork checkpoint link. No HA configuration or production integration was changed.


## CI evidence for current documentation checkpoint — 2026-11-28

Push workflows were queried for branch-head commit `7cc1091f07e3658e7cdf9653dca33fd7bbd8b8b9`. The Phase 4 development validation workflow run `46213372970` completed successfully; it compiles and imports the integration files currently present on the branch, which are still the upstream 1.8.5 baseline. It does not exercise the staged candidate source or the staged regression tests. Hassfest run `46213372954` passed. HACS run `46213372978` failed, consistent with the fork metadata/settings limitation already documented. These are observed workflow results; no candidate test or release criteria have passed.


## Phase 4C current checkpoint — 2026-11-29 (authoritative status)

This section supersedes earlier Phase 4C text in this file that described fork access, device selection, CI, authorization fixes, or regression tests as pending. Earlier dated entries remain historical observations.

### Architecture and migration

- Approved for candidate development: Smart Home Zones device eligibility is an explicit multi-select config-entry option, in addition to the existing global enable option. Choices use already-cached coordinator equipment records and make no API request.
- Device identifiers are stored only in the local Home Assistant config entry. No production IDs are in this public repository; tests use synthetic IDs.
- Existing entries without the new option are distinguishable as “Not configured (migration required).” Both unconfigured and explicitly empty selections fail closed to zero zone requests. The global toggle also suppresses calls without erasing selection. Previously selected IDs remain in the selector when absent from current coordinator data.
- Migration is not automatic and has not been run in production. Keep the current downstairs-only behavior by explicitly choosing the five supported downstairs devices during a separately approved production migration, verifying the resulting list, and then activating the reviewed candidate. Do not enable upstairs Smart Home Zones before its firmware upgrade.
- Capability discovery may later recommend devices; it must not silently add selections.

### Candidate implementation and authorization

Candidate source, tests and CI changes are committed on `phase4-candidate`. The current tested candidate SHA is `dfdea2279895dc48c0019511cf145bf6f4c1f6d2`; it is a development candidate, not a production release.

- Cached subscription authorization is invalidated on relevant HTTP 401/403 responses from subscription lookup or equipment write responses.
- Parameter writes and Smart Home Zone writes use the same fresh authorization gate, including a dispatch-time check after any quota wait.
- The existing explicit `writable_without_subscription` behavior is preserved. No stale, unknown or expired subscription grant authorizes a subscription-gated write.
- HTTP GET requests may retry rate limits under the existing server-header-aware policy. Equipment write requests remain single-attempt; no blind retries were added.
- Candidate defaults retain the 600-second telemetry interval, firmware metadata caching, notifications disabled, and existing entity identities. Production options were not changed.

### Regression and CI results

The workflow `.github/workflows/phase4-validation.yaml` now compiles and imports the candidate, then runs `python -m unittest discover -s tests -v` under Python 3.14.2 with Home Assistant Core 2026.11.3. It prints the candidate SHA to tie results to the tested source.

- Candidate validation run [46224720441](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46224720441), exact SHA `dfdea2279895dc48c0019511cf145bf6f4c1f6d2`: passed, 34 tests in 0.081 seconds. Coverage includes selection/migration, request counts, cache expiry/invalidation, optional and partial failures, 401/403/429 classification, write dispatch/no-retry behavior, quota reservation/priority, concurrency, cancellation, entity freshness and unload lifecycle.
- Hassfest run [46224720488](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46224720488), same SHA: passed.
- HACS run [46224720449](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46224720449), same SHA: failed only repository metadata checks: no valid repository topics and GitHub Issues disabled. No admin setting was changed. This is not an application regression result.
- The initial candidate run failed four test assertions/setup errors; the follow-up fixes were test-fixture/schema assertion corrections. The final 34-test run passes. No production defect was diagnosed from those initial harness errors.

### Development and recovery

- Development fork: [JeffBasso/home-assistant-myuplink](https://github.com/JeffBasso/home-assistant-myuplink), upstream [jaroschek/home-assistant-myuplink](https://github.com/jaroschek/home-assistant-myuplink). `main` remains the immutable upstream 1.8.5 baseline; use `phase4-candidate` for review.
- Local process execution remains unavailable in this Codex environment, so GitHub Actions is the verified isolated test runner. No credentials, tokens, live config, or diagnostic snapshots are stored in CI.
- No versioned development release is tagged yet. Do not install via HACS while its metadata check is failing. For review, inspect the exact candidate SHA and diff. For any later approved manual activation, back up the currently installed patched integration and options, validate the selected downstairs IDs and configuration, install only the reviewed SHA, then use the separately approved Core restart. Keep the backup until live verification finishes.
- Rollback: restore the exact pre-activation integration files and config-entry options from the verified backup; validate config; perform a Core restart only with separate approval. Do not restore a full Home Assistant backup to undo only this custom integration.
- Production activation gate remains closed: this assignment did not activate candidate code, change HA options, restart Core, or issue equipment commands.

### Home Assistant handoff status

The connected Home Assistant tools can read `packages/climatemaster_handoff.md`, but no approved tool can edit Markdown under `packages/`. No filesystem restriction was bypassed. The exact sanitized patch is supplied at `docs/patches/climatemaster_handoff_phase4c.patch` for application by an authorized editor. Until it is applied, the HA handoff reconciliation is pending; this repository document does not substitute for it.
