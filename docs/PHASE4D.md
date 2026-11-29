# Phase 4D — release preparation and deployment readiness

Updated 2026-11-29. This is a pre-deployment readiness checkpoint, not production approval.

## Release candidate

- Preserved upstream `main` at myUplink 1.8.5 commit `490085d5d2c31765662e0ddd6394936898e35036`.
- Release branch `release/1.8.6-beta.1` was created from the validated candidate branch head `510606eb6587f1b652332820452c1b85f1285280`.
- The integration manifest now reports `1.8.6-beta.1`. The complete package is the Git tree at release commit `55b74ff341c855aa6d375c69b38eda482fc5ed0e`.
- The package includes `custom_components/myuplink/diagnostics.py`, the sanitized read-only Smart Home Zones reporter. Tests verify diagnostics uses cached coordinator data and does not issue an additional HTTP request.
- Exact release-commit CI: Phase 4 validation run [46231141493](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46231141493) passed all 34 offline tests; hassfest run [46231141271](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46231141271) passed. HACS run [46231141500](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46231141500) failed repository metadata only.
- `docs/releases/1.8.6-beta.1.md` contains draft notes and install/recovery instructions. No GitHub Release object or tag was created: the connected GitHub tools do not expose a release-creation operation. The owner can create a pre-release after the activation gate and metadata requirements below are resolved. Set the release target to the exact reviewed release commit and use the draft notes. The GitHub-generated source archive at that SHA is the package tested by Actions; do not upload a rebuilt tree.
- Do not submit an upstream PR.

## HACS owner actions

HACS validator output identifies only two metadata failures: missing valid repository topics and Issues disabled. The fork is separate from upstream, and no administrative setting was changed.

Owner steps:
1. Open the fork's **Settings → General → Features** and enable **Issues**.
2. From the repository page, edit **About → Topics**. Use the upstream repository's established topics: `hacs`, `hacs-integration`, `home-assistant`, `home-assistant-integration`, `myuplink`, `nibe`, `nibe-f`, and `nibe-s`.
3. Re-run the HACS workflow and verify it passes for the release commit before publishing.

The current HACS docs require a public GitHub repo, valid repository metadata, successful HACS validation, and (for default-repository inclusion) a full GitHub release rather than a tag alone. These are publication/distribution checks, not integration regression tests. References: https://hacs.xyz/docs/publish/include/ and upstream repo https://github.com/jaroschek/home-assistant-myuplink.

## Read-only production baseline and backup

Read-only HA inspection found:
- myUplink config entry is loaded with a 600-second polling interval, firmware retrieval enabled, notifications disabled, global Smart Home Zones enabled, and the established `writable_without_subscription` option unchanged.
- Ten myUplink iGate device registry records are present and none is disabled. Five existing downstairs ClimateMaster climate entities are present and currently report Heat. No production options were changed and no coordinator refresh was forced.
- The new per-device selector option is absent from the current entry. The running 1.8.5 integration uses the prior downstairs-only implementation; the candidate must not be installed without completing the selector migration.

A local Home Assistant snapshot named `Pre-myUplink-Phase4D-config-database` was created and verified in the snapshot list. It includes Home Assistant configuration and recorder database, reports no failed agents/folders, and contains no additional apps. It captures the current config entry, registry, integration files and history. A restore has not been tested; restoring it would roll back broader Home Assistant settings and database changes, so use it only as recovery after confirming the contents and consequences. Do not publish its identifier or archive.

A narrow rollback set was also prepared and read back:
- Existing `api.py.pre-phase4.bak`, `__init__.py.pre-phase4.bak`, `const.py.pre-phase4.bak`, `config_flow.py.pre-phase4.bak`, `update.py.pre-phase4.bak`, and `entity.py.pre-phase4.bak` each match the active file byte-for-byte.
- `manifest.json.pre-phase4d.bak`, `strings.json.pre-phase4d.bak`, and `translations/en.json.pre-phase4d.bak` match their current active files byte-for-byte.
- `options.pre-phase4d.json.bak` matches the current config-entry options and contains no credential fields.
- The candidate adds `diagnostics.py`; rollback removes that new active file.

These local copies are under `custom_components/myuplink/` with backup-only suffixes, so HA does not import them as modules. No active source, options, device identities, or runtime behavior changed.

## Migration runbook

No production migration has occurred. After explicit deployment approval:
1. Keep the current config entry and credentials; do not remove/re-add the integration.
2. Preserve scan interval 600 seconds, firmware on, notifications off, and global Smart Home Zones on.
3. Install only the reviewed release commit from a backup copy. The candidate treats an absent selection as “migration required” and sends zero Smart Home Zones requests. This intentionally fails closed, so zones may be temporarily unavailable until selection is saved.
4. After candidate setup populates the selector from cached coordinator device records, open myUplink options and explicitly select only the five supported downstairs devices. Leave all upstairs devices unselected. Save options and allow the existing options flow to reload the integration.
5. Verify the persisted selection count and cached zone data. Confirm the upstairs exclusion, the five downstairs zone request targets, and existing entity IDs before proceeding to normal scheduled refresh observation.
6. The UI cannot expose the new selector before the candidate is loaded. Therefore a transient zone-data gap between first setup and saving the selection is an acknowledged migration limitation. Communicate it before approval; do not describe the migration as seamless.

Keep current entity/device IDs and avoid integration removal. The candidate preserves existing unique-ID construction, but the production migration has not yet been verified live.

## Rollback and unresolved deployment readiness

The verified config/database snapshot is the broad recovery point. Before installation, also keep a file-level copy of the current `custom_components/myuplink/` tree and a record of the current config-entry options so the integration can be rolled back without restoring unrelated Home Assistant changes. The available HA engineering file-write tool does not allow writes under `custom_components/`, and the current session has no approved direct file-write path there; that narrow copy is not yet verified. Do not install until an authorized File Editor/SSH operator has made and checked it.

For rollback, restore the exact previous integration directory and config-entry options, validate configuration, and obtain approval before restarting Core. Avoid a full config restore unless narrow file rollback fails; a full restore affects other Home Assistant settings/history. Keep the snapshot until the rollout passes.

Outstanding gates:
- HACS topics and Issues require owner settings changes.
- Publish the versioned GitHub pre-release using the reviewed commit through GitHub UI; no release API is available here.
- Make and verify the file-level rollback copy before installation.
- Separately approve candidate installation/restart.
- Observe six normal scheduled refreshes, then inspect cached zone diagnostics and prepare Phase 5 equipment/zone discovery. No live 46/26 request comparison or zone response preview is available yet.
