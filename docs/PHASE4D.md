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


## Self-provisioning architecture review — proposed (2026-11-29)

**Status: architecture proposal for review.** No substantial rewrite, dashboard edit, entity change, or production setting change has been made for this review. This supersedes the manual YAML/package and standalone blueprint direction if approved; existing deployments stay in place until a tested migration is approved.

### Findings from the installed system and candidate source

- The installed instance is Home Assistant Core 2026.11.3, frontend 20261028.8, Python 3.14.10 on HAOS 18.5.
- The instance has storage-mode Lovelace dashboards. ClimateMaster HVAC, Hot Water and Diagnostics already exist as separate dashboards. The shared operations UI is a 14.5 KB inline custom card; Bubble Card 3.4.3 and other frontend resources are installed.
- The release candidate's myUplink integration already creates Smart Home Zone climate entities from its coordinator snapshot. Its current climate entity advertises target-temperature support and discovered HVAC modes; it reads temperature, humidity, and setpoints and writes a zone mode or target through the zone API. It does not yet provide the full ClimateMaster Equipment Model or the approved complete compact UI.
- Production currently uses five Home Assistant Template Climate entities in `packages/climatemaster.yaml`; `packages/climatemaster_equipment.yaml` is the single manual membership definition. These existing IDs, registry entries, and recorder history must be retained through migration.
- HA registry evidence previously confirmed five downstairs iGate devices but no native parent-device links proving their physical-unit membership. Basement Landing hosting indexed unit and multi-zone points is not evidence that it is a master or the parent of the other four iGates. Smart Home Zones response-level associations still require runtime verification.

### Proposed architecture

1. **Keep myUplink as the only cloud client and coordinator.** Its 600-second telemetry refresh, metadata caches, request limiter and existing rate-limit fixes remain the only data collection path. Discovery and all entity platforms consume its in-memory coordinator data; no ClimateMaster polling or second API client is introduced.
2. **Make the integration config entry the authority for equipment membership and local overrides.** The integration derives candidate equipment, device, zone and capability records from existing systems/devices/firmware/Smart Home Zone responses. It persists only stable user-confirmed associations, names and overrides locally in the config entry. Explicit API relationships take precedence; ambiguous physical parentage enters a guided confirmation step. Temporary missing data marks telemetry stale/unavailable without deleting known relationships or registry identities.
3. **Provision native integration entities from the resolved model.** Use the climate platform for confirmed zones and expose only verified native features. Create one HVAC Equipment Device (the Parent Device in Home Assistant's device registry) per verified physical unit, with its own diagnostic/status entities. Represent an associated thermostat as a Child Device only when the equipment relationship is verified. Use native `water_heater` entities only for confirmed supported DHW controls. Add sensor/number/select/switch entities only for distinct real capabilities; do not duplicate coordinator data or make unsupported controls appear writable. Attach diagnostic/fault entities to the HVAC Equipment Device. Capability changes add newly supported entities; temporary or removed devices become unavailable first, and registry/history is not automatically purged.
4. **Keep equipment control in the physical ClimateMaster firmware.** Integration climate/water-heater methods route supported commands through the shared request scheduler and native writable points. No environmental control loop is added. Mode coordination, if later enabled, is an explicit opt-in integration policy with command acknowledgement and loop suppression, no master, and no setpoint copying. DHW remains independent of space mode synchronization.
5. **Retire blueprints and YAML as required install steps.** Integration-managed entities and config-entry options replace the separate thermostat blueprint and equipment-membership YAML for new installations. The current YAML entities remain a legacy migration source until each old zone maps to the new unique ID/entity and its history is verified.

HA integrations natively set up config-entry entity platforms and register devices/entities through the device/entity registries; Register the HVAC Equipment Device with stable `DeviceInfo` identifiers. Represent an associated thermostat as `ChildDeviceInfo` with `parent_device_id`; Core requires the parent to be registered first under the same config entry/subentry. Do not create Child Device relationships when physical membership is uncertain. Core 2026.11.3 deprecates `via_device` in favor of `ChildDeviceInfo`. This is a better fit than a standalone automation blueprint for auto-discovered zones and equipment. The current association evidence is insufficient to automatically assign every device, so only ambiguous membership requires user confirmation. References: [integration configuration flows](https://developers.home-assistant.io/docs/configuration_yaml_index/) and [Home Assistant Core myUplink climate source at the candidate](https://github.com/JeffBasso/home-assistant-myuplink/blob/release/1.8.6-beta.1/custom_components/myuplink/climate.py).

### Component boundaries and upstream path

Keep one config entry and OAuth session. The generic myUplink transport, quota scheduler, metadata cache, coordinator, and reusable telemetry entities remain separable, reviewable changes suitable for independent upstream contributions. ClimateMaster-specific Equipment Model capability normalization, association resolution, HVAC Equipment Device creation, mode-coordination policy, DHW semantics, and dashboard cards live behind a product adapter in the same installed integration package. This avoids a second integration/auth flow while keeping product assumptions and tests out of generic API changes.


### Canonical terminology and registry mapping

- **Equipment Model**: the single authoritative internal representation of physical equipment, its confirmed membership, capability profile, and local association overrides.
- **HVAC Equipment Device**: the Home Assistant device-registry entry representing a confirmed physical HVAC unit. It serves as the **Parent Device** only when verified thermostat Child Devices are linked to it.
- **Child Device**: a thermostat's Home Assistant device-registry representation only when the physical equipment relationship is verified. Otherwise it remains an independent device with no inferred parent.
- Use source names such as `EquipmentModel` and `HVACEquipmentDevice`; do not use deprecated terminology in class, variable, option, label, or translation names. Configuration labels use “Equipment Model,” “HVAC Equipment Device,” “Parent Device,” and “Child Device” consistently.
- Use Home Assistant Core 2026.11.3 registry conventions: `DeviceInfo` with stable identifiers for the HVAC Equipment Device; `ChildDeviceInfo(parent_device_id=...)` for a verified child, with the parent registered first in the same config entry/subentry. Do not introduce new uses of deprecated `via_device`.
- Do not rename registered entity IDs or unique IDs to standardize display terminology. No master thermostat is defined.

### Frontend and dashboard deployment

Use **one reusable Lovelace frontend module with a small set of visual-editor cards**, not a dedicated sidebar panel. Proposed cards are equipment operations (mode/fan/humidity/utilization plus dynamic zone rows), individual zone controls, DHW, and diagnostics. They all read the same native entity states and device/equipment membership model. The existing responsive layouts and animation behavior remain the visual acceptance target; Bubble Card may continue to provide popups but is not a backend dependency.

Package the JS/CSS with the integration and load it through Home Assistant's frontend custom-module mechanism, with versioned URLs and unload cleanup. Core 2026.11.3 exposes `frontend.add_extra_js_url` / `remove_extra_js_url` specifically for custom integrations. Each card should implement the native card-picker configuration editor (`getConfigElement` / `getStubConfig`) so users can add and edit one component without YAML. A component can be selected by equipment entity/group; zone and capability lists are resolved from HA state, not embedded ID lists. The already installed inline operations card is the prototype to modularize, not a second source of control logic.

Offer three deployment choices through the integration's visual dashboard setup: (a) create a dedicated storage dashboard, (b) add selected views/cards to a user-selected dashboard, or (c) no dashboard. Allow more than one destination and let the user choose equipment, screen set, tab titles and sidebar visibility. No dedicated ClimateMaster sidebar panel is required. Keep placement records in the config entry, but keep card layout and user edits in Lovelace.

**Lifecycle rule:** dashboard deployment is opt-in and idempotent. Use a user-session visual setup wizard to read a selected dashboard and write a merged config through Home Assistant's Lovelace WebSocket/editor mechanisms; never edit `.storage` files. Before save, re-read/compare the chosen config so concurrent user edits are not overwritten. Mark only ClimateMaster-created cards/views; never replace unrelated content. After initial placement, updating the frontend module updates component behavior without rewriting dashboard layouts. If the user moves/deletes a deployed card, do not recreate it automatically. Integration removal leaves user dashboards intact; explain how to remove components from the dashboard editor.

Core 2026.11.3 supports storage dashboard creation/listing and an admin-only `lovelace/config/save` WebSocket command used by the frontend. This is not a backend config-entry dashboard provisioning API. Therefore direct backend mutation of Lovelace internals is out of scope; the visual wizard is a required technical spike and must be tested on 2026.11.3 before promising automatic deployment. The fallback is a card-picker workflow with no dashboard changes. References: [Lovelace dashboard guide](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/lovelace/dashboard.py) and [Lovelace WebSocket implementation](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/components/lovelace/websocket.py).

### Configuration and deployment sequence

1. Install the myUplink integration from HACS/Marketplace and complete the existing OAuth authentication.
2. First normal coordinator refresh discovers systems/devices and cached metadata. The integration inventories capabilities without an extra cloud request.
3. Auto-associate only when myUplink relationship fields and actual zone responses verify the physical hierarchy. Present a compact confirmation screen only for ambiguous units/zones; preserve the upstairs Smart Home Zones exclusion until its firmware upgrade is verified.
4. Create the resolved Equipment Model and native platforms idempotently. Keep the existing polling period and entity IDs; expose pending/stale/availability separately.
5. Offer visual dashboard deployment choices (or none). The wizard previews exact destination changes before writing. Card-picker access remains available at any time.
6. Reconcile on already scheduled coordinator updates, cache expiry, firmware revision change, or a user-requested rediscovery. Do not fetch firmware/zone metadata every telemetry cycle. Added capabilities are added; renames keep IDs stable; temporarily missing devices remain registered and unavailable. Removed hardware is not automatically erased.
7. After the entity migration is proven on a test copy, remove only obsolete ClimateMaster YAML climate/group declarations. Keep a rollback copy until IDs, histories, controls, dashboards and recovery have passed acceptance checks.

### Migration, testing and recovery requirements

For this installation, preserve the existing myUplink config entry, credentials, ten iGate identities, all entity IDs/history, 600-second interval, firmware enabled, notifications disabled, and downstairs-only Smart Home Zones selection. Build an explicit old-to-new entity mapping and test recorder continuity on a clone before changing platform ownership. Do not allow old Template Climate and new myUplink climate entities to compete for the same writable points. If entity-registry identity cannot be safely adopted, keep the legacy climate entity and bind it to the resolved model rather than accepting an entity-ID suffix or history split.

Acceptance tests must cover cold/warm metadata caches, repeated idempotent discovery, firmware/capability change, added/renamed/missing/removed zone behavior, ambiguous associations, stable entity IDs, recorder history continuity, no duplicate entities, no additional API polling, unsupported controls hidden/disabled, stale state, and rollback. Dashboard tests must cover new/existing/no-dashboard deployment, multiple destinations, config conflict, unrelated card preservation, customized and intentionally removed cards, updates without layout replacement, mobile/desktop rendering, and integration removal.

### Alternatives and unresolved gates

- **Blueprints plus equipment packages:** rejected as the target install architecture because they require manual YAML/import and duplicate membership/configuration; retain only as historical fallback during migration.
- **Dedicated custom frontend panel:** not selected because the requirement is native dashboard placement flexibility and no mandatory sidebar item. A hidden panel would add a second navigation surface without removing the dashboard-card lifecycle problem.
- **Native-only Lovelace tiles:** useful for generic controls but cannot reproduce the approved compact repeated zone rows and operating animations without card-mod/extra stacks. Use native cards for entity details and a first-party custom card only for the operational/diagnostics compositions.
- **Automatic association:** unresolved until response-level zone IDs and explicit parent equipment fields are verified downstairs and upstairs post-firmware. Do not infer parentage from room area or shared iGate point hosting.
- **Dashboard write contract:** the frontend WebSocket editor mechanism is supported by current Core source, but there is no integration-facing public dashboard provisioning API. Prototype the authenticated visual wizard and optimistic conflict handling before promising automatic dashboard edits.
- **Climate entity migration:** the current Template Climate IDs use a different platform/unique-ID namespace than myUplink zone climates. Stable ID/history adoption across that platform change is not proven; require a recorder/registry migration test before deleting YAML.
- **Status:** this is an architecture proposal, not approved implementation. No production change, entity migration, dashboard edit, Core restart, equipment write, or API refresh was performed for this review.


## Home Assistant handoff application status — 2026-11-29

The authoritative HA file `packages/climatemaster_handoff.md` has not been modified: the connected HA tools can read it but have no approved Markdown write operation for `packages/`. The exact sanitized combined replacement patch is [`docs/patches/climatemaster_handoff_phase4d.patch`](patches/climatemaster_handoff_phase4d.patch). Its original hunk was checked against the current HA file at line 374 and matches exactly; the hunk counts were verified. Apply it through an authorized HA File Editor/Studio Code Server or SSH session, after saving a copy, then verify the result retains the following `## Next architecture decisions` section. Do not apply the older Phase 4C-only patch first. Until applied, the HA handoff update remains pending.


## ClimateMaster application implementation checkpoint — 2026-11-29

**Status: development implementation, not activated in Home Assistant.** The user approved implementation of the Glen Ellyn ClimateMaster application. Production remains on the known working patched myUplink 1.8.5 installation; this branch does not change production configuration or restart Core. The candidate branch `climatemaster-application` is based on `release/1.8.6-beta.1` and advances the integration manifest to `1.8.6-beta.2`. Upstream `main` and the prior release branch are unchanged.

### First application component

- `custom_components/myuplink/frontend.py` registers a static card module using Home Assistant's asynchronous HTTP static-path API and loads it through the supported frontend extra-JS registration.
- `custom_components/myuplink/frontend/climatemaster_hvac_card.js` provides `custom:climatemaster-hvac-card`, its card-picker metadata and visual configuration editor.
- `tests/frontend/climatemaster_hvac_card.test.mjs` exercises card registration and mocked state rendering. CI adds Node.js syntax and test steps to `.github/workflows/phase4-validation.yaml`.
- The card is read-only. It consumes existing Home Assistant state; it does not use an API client, polling, a timer, or service calls. It shows each configured climate entity's room temperature, current RH, active native target, HVAC mode, and actual `hvac_action`. Optional equipment bindings show online state, reported mode, fan telemetry and utilization only when current. Capacity appears as utilization only when fresh and unit-tagged percent. Old or missing telemetry is shown as unavailable/stale, without active-state animation. A zone click opens native More Info.
- The visual editor selects one or more climate entities and optional availability/mode/fan/capacity sensors. No YAML is required. The card supports a compact mobile layout and respects reduced-motion preferences.
- Python configuration, unit/attributes, hassfest, CI, live UI and screenshot acceptance are **not yet verified** at this checkpoint. No production card resource or dashboard layout was changed.

### Equipment identity and membership evidence

The live device-registry query returned no associated device for any of the five existing `climate.climatemaster_*` Template Climate entities. This means current registry relationships cannot dynamically populate the zones. The dashboard's existing static membership and `packages/climatemaster_equipment.yaml` remain the verified downstairs membership source; shared point coverage, room names, or the Basement Landing reference iGate do not establish parentage or a master thermostat.

The first card therefore has an explicit visual entity selector until the Equipment Model supplies verified equipment membership. This provides a no-YAML read-only component but does not yet fulfill automatic zone discovery. Next backend work is to build the minimal ClimateMaster Equipment Model from existing coordinator/config data, use the already verified downstairs membership or an owner-confirmed association, expose native entity bindings, and let the same card discover children from that model. Do not create speculative Child Device registry links. Where a parent/child relationship is verified, follow current Core conventions (`ChildDeviceInfo(parent_device_id=...)`); preserve all established entity IDs and unique IDs.

### Data freshness and observed state

At the read-only check on 2026-11-29, all five climate entities existed and retained their established IDs. Their reported timestamps were older than the card's configured 25-minute freshness window. Their state values were not treated as live verification. Runtime card behavior must be checked only when normal scheduled updates restore fresh states; no forced cloud refresh was requested. Card availability and status logic is deliberately conservative: it uses native entity timestamps and `hvac_action`, never equipment mode alone to claim active zone operation.

### Testing and rollout gates

The dedicated Node regression tests and JavaScript syntax checks have been added to the candidate workflow. Their workflow result must be checked against the exact candidate head before calling the card validated. Candidate Home Assistant tests, compile/import, hassfest and mock integration regression tests must also pass. The card has not been installed in the HA instance and no production restart occurred.

Before production activation:
1. Confirm CI pass for the exact `climatemaster-application` commit and review the complete diff.
2. Verify a file-level copy and the config-entry option rollback path. Preserve the current 1.8.5 source, credentials, entity IDs, history, 600-second refresh, firmware enabled, notifications disabled and downstairs-only Smart Home Zones selection.
3. Obtain explicit approval for the candidate installation and Core restart.
4. After that approval, install and passively verify the card and fresh states; do not issue equipment writes. Physical command tests need separate approval.
5. Roll back by restoring the exact saved integration tree and prior config-entry options, validate configuration, and restart only after approval. Leave existing Template Climate entities active until entity/recorder migration is independently proven.

### Current scope decisions

The initial Glen Ellyn application includes two geothermal units, their associated iGate zones when membership is confirmed, independent DHW, and shared diagnostics. The three independent basement hydronic thermostats stay in the inventory; do not provision them, add controls/dashboard rows, or implement radiant-over-forced-air priority until the ClimateMaster application is operational and validated. At that future phase, radiant floor heating has priority over basement forced-air heating. The Campton Hills HVAC and predictive-energy project is separate and must not share membership or implementation state.

See `docs/CLIMATEMASTER_ROADMAP.md` for the active sequence, acceptance criteria, phase status and recovery gates.


#### Exact candidate verification status

The HVAC frontend source and its regression tests are present at source/test commit `c42e48714926433fc091b27109ec9452d88a1a19`. The tests are committed and the workflow includes Node.js 22 syntax/test steps, in addition to the existing pinned Home Assistant Python test run. In this execution environment, the local process helper failed before starting and the connected GitHub status/Actions-run tools did not return a run for this branch. Therefore no test result is claimed. CI, Python tests, hassfest, rendering, and live freshness checks remain required before production approval.


## Overnight application implementation checkpoint — 2026-11-29

**Status: development-only; production remains unchanged.** Branch `climatemaster-application` is based on `release/1.8.6-beta.1`; candidate manifest `1.8.6-beta.2`. The exact candidate checkpoint `f73ef0a760c930283d1dfa6ae1e258f965eb218e` passed 40 Python regression tests, 11/11 frontend tests, compile/import and hassfest. See [Python/frontend run 46237684174](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684174) and [hassfest run 46237684141](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684141). Desktop and mobile browser screenshots were generated from synthetic fixtures in [run 46237684156](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684156); download artifact `climatemaster-synthetic-screenshots`. This is not a live HA installation test.

### Implemented in the candidate

- `equipment_model.py`: local stable equipment definitions resolve explicitly selected device membership, cached Smart Home Zone identities and names, optional explicitly confirmed climate bindings, native point sources, capabilities, firmware version and data freshness. Duplicate point ownership is hidden until resolved; absent or offline configured devices are retained. No extra API request is made.
- Options Flow: add/update/remove equipment groups from already cached devices and zones, preserve selected IDs through temporary unavailability, and explicitly bind a zone to an existing climate entity. Saving options reloads the integration so entities reflect the saved local model.
- Native entity provisioning: one HVAC Equipment Device model sensor and native measurement sensors are created under the equipment parent. Explicitly assigned iGate devices receive `via_device` only when membership is unique; conflicts fail closed. Native points include mode, capacity, blower speed, loop measurements, leaving-air and supported DHW measurements. Loop temperature differential is calculated as entering minus leaving water temperature and has calculated provenance. Existing Template Climate IDs/history are not changed.
- Frontend module: one integration-shipped, versioned frontend URL registers three card-picker components with visual editors:
  - `custom:climatemaster-hvac-card`: dynamic zones from the selected Equipment Model; mapped climates use native room data and `hvac_action`; unbound cached zones clearly report activity unavailable. Fresh capacity uses native percent; fan rotation requires fresh positive blower speed. Heat/cool pulse uses native zone action and respects reduced motion.
  - `custom:climatemaster-diagnostics-card`: groups cached native measurements; empty groups remain visibly unavailable; user-selected native sensors can open their More Info/history.
  - `custom:climatemaster-dhw-card`: read-only view of selected native `water_heater` states, independent from HVAC synchronization.
- All cards read HA entity state only. No service calls, API clients, extra polling or equipment commands. Responsive test fixtures cover 1, 3, 5, 10 and 20 zones.

### Remaining gates and limits

- Associations are only as verified as local explicit user selection. The five existing production Template Climate entities currently have no device-registry relationship; their recorder IDs and ownership remain unchanged. Existing-template to native-climate history migration is unproven.
- Equipment mode synchronization, setpoint/fan/humidity write UI, command serialization/acknowledgment, loop protection, full DHW write semantics, compressor/energy/fault native mappings, and dashboard placement wizard are not implemented.
- No isolated full Home Assistant instance or live fresh equipment telemetry was available. No production install, restart, config edit, physical command or firmware change occurred.
- HACS validation is blocked only by repository metadata: Issues are disabled and no valid repository topics are configured ([HACS run 46237684161](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684161)). Owner/admin action is required; none was performed.
- `packages/climatemaster_handoff.md` was not modified. The current sanitized patch is `docs/patches/climatemaster_handoff_application_checkpoint.patch`; apply and read back through an authorized HA file editor before saying the handoff is reconciled.

See `docs/CLIMATEMASTER_ROADMAP.md` and `docs/CLIMATEMASTER_APPLICATION.md`. Production installation still requires review, file/config backup and explicit activation approval. Physical equipment testing remains a separate approval gate.


## Application candidate checkpoint — native per-zone HVAC controls

- Current application candidate: myUplink manifest 1.8.6-beta.3 on climatemaster-application; the upstream 1.8.5 baseline and production Home Assistant remain unchanged.
- The HVAC card now offers per-zone mode and target-temperature adjustments for fresh, explicitly bound climate entities via Home Assistant climate services. It derives allowable mode and target bounds/step from the entity state, suppresses duplicate pending writes, blocks stale/unavailable targets, and displays a pending or failed status without optimistically changing reported telemetry. It does not synchronize the equipment group or call myUplink directly.
- Offline tests invoke mocked Home Assistant service calls and cover service payloads, per-zone targeting, range/increment use, stale-state rejection, duplicate pending suppression and service failure.
- Candidate 9747da1bf074ed90ed0c32abb040cc90f2f9f5fe passed 40 Python tests and 15 frontend tests, compile/import and hassfest. See [Python/frontend Actions](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46298954878) and [hassfest Actions](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46298954846). This CI run tested mocked behavior only; no live HA or equipment writes.
- The synthetic HVAC browser fixture now enables buttons through an in-memory mock only. A second synthetic page demonstrates read-only DHW and diagnostics. The screenshot workflow captures desktop and mobile variants for both.
- Remaining limits: no group mode sync, backend command acknowledgment/serialization, fan/humidity write controls, live entity/registry verification, individual single-thermostat card, dashboard placement wizard, or verified DHW write capability. HACS metadata still requires repository owner action. Production remains gated.
- Reference docs: docs/CLIMATEMASTER_APPLICATION.md, docs/CLIMATEMASTER_ROADMAP.md, docs/patches/climatemaster_handoff_application_checkpoint.patch and MORNING_REVIEW.md. The actual packages/climatemaster_handoff.md remains pending authorized edit and readback.


## Application card capability hardening — verified checkpoint

The follow-up implementation commit `d61e4a302beba19d088e2b348ae8ed0654973106` tightens the native climate card controls. The card requires fresh mapped entity state, explicit target-temperature support, a positive target step and finite min/max limits before enabling +/- controls. Zone power actions require an explicitly supported requested mode. Stale, missing, or unsupported controls are suppressed. Failed native calls remain visible and can be retried; duplicate pending calls are suppressed. Active heating/cooling pulses the power icon with reduced-motion support. Mobile grid placement was adjusted for the action row.

Exact commit validation: 40 Python tests, 17 frontend tests, Python compile/import, JavaScript syntax, and hassfest passed. The demo workflow also passed and created artifact `climatemaster-synthetic-screenshots` for HVAC, diagnostics and DHW desktop/mobile pages. Runs: [validation 46299644764](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644764), [hassfest 46299644820](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644820), [screenshots 46299644825](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644825). HACS still fails only because an owner/admin must enable Issues and add valid HACS topics. No runtime Home Assistant or equipment write was tested.
