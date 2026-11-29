# Engineering handoff

Updated 2026-11-29. This is the current resumable checkpoint for Glen Ellyn ClimateMaster development.

## Repository and checkpoint

- Repository: JeffBasso/home-assistant-myuplink.
- Active application branch: climatemaster-application.
- Close sequence: workflow documents were applied as 23ed77031dc0cd7870ac9eed2fdba25fdeaa2b12 (source f894c422461fc0138e90935ebb1d30dd3be40cec); close record d3edbf8db81ce57456c6e154f1033d19fb51292e; review correction cca69115c20e97ee2f7fd8f14e0799b94d3250fd. This handoff reconciliation is based on branch head cca69115c20e97ee2f7fd8f14e0799b94d3250fd.
- Current manifest candidate: 1.8.6-beta.3. This is a development candidate; no GitHub Release or tag was created.
- The working implementation remains at source checkpoint d61e4a302beba19d088e2b348ae8ed0654973106. The close commits after the tested application checkpoint are documentation-only.
- Upstream main and release/1.8.6-beta.1 history remain preserved. No force push or history rewrite occurred.
- The local shell helper failed to start (setup refresh error). Therefore local git status, worktree list, uncommitted files and unpushed commits could not be inspected. The remote branch ref and commit tree were inspected; the remote contains committed state only. Do not claim the local checkout is clean. A new session must run DAILY_START.md's local checks before making further edits.

## Scope and operating boundaries

Glen Ellyn ClimateMaster only: two geothermal HVAC units, up to five iGate zones each when association is verified, supported DHW, and equipment diagnostics. Basement hydronic controls and priority, Campton Hills, predictive energy management, solar/energy allocation, and general framework work remain excluded. Upstairs Smart Home Zones stays excluded until the firmware gate. Keep the existing myUplink coordinator, 600-second polling, firmware retrieval enabled, notifications disabled, and API patches.

Production Home Assistant was not accessed for mutation, restarted, or installed. No physical equipment command or firmware installation was performed. No production credentials or identifiers were copied.

## Implemented and tested

- Equipment Model and options flow use cached coordinator data plus explicit local group/member selection and zone-to-climate bindings. No membership is inferred from room names or shared point values. Temporarily missing selected IDs are retained.
- HVAC Equipment Device model and measurement entities expose fresh, unambiguous native readings where available; loop temperature differential is explicitly calculated.
- HVAC, diagnostics and DHW Lovelace cards are registered through the integration with visual configuration editors. HVAC renders model zones and native values. It provides per-zone mode/temperature calls only when state is fresh and native entity capabilities/ranges are explicit. It suppresses duplicate pending actions, surfaces failures, allows retry, and does not directly call myUplink.
- DHW and diagnostics cards are read-only. DHW target propagation and equipment write ownership remain unverified.
- Existing Template Climate entities were not retired or renamed. No history migration is implemented.
- Synthetic HVAC/demo values and mocked service calls are not live Home Assistant or equipment acceptance.

## Exact validation evidence

At exact documentation-only commit cca69115c20e97ee2f7fd8f14e0799b94d3250fd (which includes the same tested implementation source):

- Python regression tests: 40 passed.
- Frontend Node tests: 17 passed.
- Python compile and changed-module imports: passed.
- JavaScript syntax check: passed.
- Hassfest: passed.
- Synthetic HVAC, diagnostics and DHW desktop/mobile screenshot workflow: passed. Artifact climatemaster-synthetic-screenshots, run [46300991682](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991682).
- Validation workflow: [46300991692](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991692).
- Hassfest workflow: [46300991690](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991690).
- HACS workflow: [46300991705](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991705) failed only because owner-controlled repository metadata is missing: valid HACS topics and Issues enabled. No repository settings were changed.

These checks cover tests and synthetic rendering only. There is no isolated Home Assistant test-instance acceptance, fresh live telemetry validation or physical write verification.

## Unresolved implementation gates

1. Build a backend-owned equipment command coordinator for shared Heat/Cool synchronization; preserve Off zones, setpoints and group isolation, serialize/rate-limit commands, and handle acknowledgment, stale responses and partial failure. Use mocks until an isolated HA test path exists; physical writes require separate approval.
2. Verify both physical equipment identities and zone memberships from native coordinator responses or owner-confirmed records. Do not infer the upstairs group or enable its Smart Home Zones before firmware upgrade.
3. Test the Options Flow, device registry relationships, climate card picker, per-zone services, cancellation/unload and entity availability in an isolated Home Assistant instance.
4. Verify native DHW controls/propagation and source behavior. Keep application DHW card read-only until control ownership is established.
5. Complete missing compressor, energy and fault diagnostic mappings; do not label derived values as native or present COP without reliable thermal/electrical inputs.
6. Demonstrate Template Climate entity ID and recorder continuity before migration; preserve current entities meanwhile.
7. Implement dashboard placement only through supported Lovelace APIs. The native picker/editor works; no placement wizard exists.
8. Resolve HACS repository metadata through owner/admin action. HACS failure is not an application regression.
9. Apply and read back the sanitized HA handoff patch with an authorized HA file editor. The actual packages/climatemaster_handoff.md remains unmodified.
10. Before more work, run local status/worktree/branch checks from DAILY_START.md in a functioning local checkout and reconcile it with this remote checkpoint.

## Deployment and recovery

Candidate installation, production configuration changes, Core restart and equipment writes remain gated. Before any approved production installation, create and verify file-level backup of the complete current integration directory and myUplink options. Preserve credentials, 600-second interval, firmware enabled, notifications disabled, upstairs Smart Home Zones exclusion, five supported downstairs device selections, entity IDs and history.

Rollback: restore the exact backed-up integration tree and prior config-entry options, validate configuration, and restart only with separate approval. No production backup was made in this session.

## Documentation record

- AGENTS.md, DAILY_START.md, DAILY_CLOSE.md and DOCUMENTATION_INDEX.md added from the owner-provided workflow commit.
- HANDOFF.md now records the exact implementation, validation evidence, blockers, recovery and next actions.
- MORNING_REVIEW.md contains the dated executive summary and links.
- docs/CLIMATEMASTER_APPLICATION.md, docs/CLIMATEMASTER_ROADMAP.md, docs/PHASE4D.md, docs/patches/climatemaster_handoff_application_checkpoint.patch, and docs/releases/1.8.6-beta.3.md remain the detailed project references.

## Next executable task

In a functioning local checkout, verify git status/worktree/branch ownership. Then review the tested candidate and begin isolated Home Assistant acceptance for equipment options and one mapped thermostat. Keep group synchronization and physical commands gated until mocked coordination and owner approval are complete.
