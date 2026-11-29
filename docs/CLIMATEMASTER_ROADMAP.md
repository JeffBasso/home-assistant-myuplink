# Glen Ellyn ClimateMaster application roadmap

Updated 2026-11-29. This is the active development roadmap for the Glen Ellyn ClimateMaster application. It excludes the separate Campton Hills HVAC and predictive energy management project.

## Scope and operating boundaries

- Two Glen Ellyn ClimateMaster geothermal units, each expected to serve five iGate thermostats; confirm membership from explicit native relationships or owner-confirmed inventory.
- Domestic hot water and shared equipment diagnostics use the existing myUplink integration coordinator and native entities.
- Three independent basement hydronic thermostats remain in the equipment inventory only. Their entities, controls, dashboards, and radiant-over-forced-air priority are deferred until the ClimateMaster application is operational and validated.
- No master thermostat or new environmental control loop. Factory equipment remains responsible for compressor allocation, DHW priority, equipment protection, and actual environmental control.
- The Equipment Model may reference entities from any Home Assistant integration. Implement only the ClimateMaster-specific minimum needed now; do not create a general-purpose framework.
- Keep the existing 600-second myUplink interval, firmware retrieval enabled, notifications disabled, and downstairs-only Smart Home Zones configuration until its separate firmware gate is resolved.

## Beta.3 baseline — overnight application build

### Equipment Model and association workflow

Implemented in the development branch from cached coordinator data only:

- `custom_components/myuplink/equipment_model.py` resolves stable, local equipment group definitions, explicit device membership, Smart Home Zone IDs/names, optional user-confirmed climate bindings, firmware versions, fresh native point ownership and capability flags.
- No membership is inferred from room names or overlapping point data. Duplicate point ownership is treated as ambiguous unless a local override resolves it. Missing and unavailable configured devices remain represented.
- The Options Flow supports add/update/remove for equipment groups, retains selected devices if they temporarily disappear, presents only cached coordinator devices/zones, and allows explicit zone-to-existing-climate mapping. It does not make cloud requests. This is an explicit-confirmation workflow, not automatic proof of physical relationships.
- `equipment_entities.py` provisions a stable HVAC Equipment Device model sensor and available native measurement entities under that parent device. It reports telemetry/firmware/zone freshness and missing members. Loop differential is clearly tagged as calculated. Capacity is marked percent only for the known native capacity point when the source omits the unit.
- iGate physical child-device registry links are not created. The current devices have their own physical identity/firmware; Home Assistant child semantics have not been validated for these device records.
- `climate.py` skips integration-created zone climates only when a user has explicitly bound that Smart Home Zone to an existing climate entity. Existing Template Climate entities and their IDs remain untouched.

### Integration-shipped frontend

- `custom_components/myuplink/frontend.py` registers one first-party module. That module registers three visual card-picker entries: `custom:climatemaster-hvac-card`, `custom:climatemaster-dhw-card` and `custom:climatemaster-diagnostics-card`.
- The HVAC card can be configured with an Equipment Model sensor. It dynamically renders that model's cached zones; a mapped climate entity supplies native HVAC action and current climate values, while unbound zones use cached Smart Home Zone readings and show activity unavailable. Freshness is conservative; no activity is invented from mode or setpoint. A mapped fresh climate entity now has an individual power toggle and temperature increment/decrement using native `climate.set_hvac_mode` / `climate.set_temperature` services. Calls are one-zone only and keep pending status separate from telemetry.
- The diagnostics card groups currently exposed native points into operation, compressor, geothermal loop, air delivery, DHW, energy and faults. Empty groups explicitly say no cached native data. Loop differential remains separate as calculated. Optional chosen native measurement entities provide native More Info/history entry; no extra polling is introduced.
- The DHW card displays selected native `water_heater` entities read-only. It does not assume shared setpoint propagation and does not participate in HVAC synchronization.
- Cards use Home Assistant state only; no frontend timers or API client. The HVAC card issues only per-zone calls to native climate services; DHW and diagnostics remain read-only. Equipment-level mode synchronization, command serialization/acknowledgment and physical write verification are not implemented.
- `demo/climatemaster_hvac.html` uses synthetic values and an in-memory mock climate-service function so screenshots show controls enabled without touching HA. `demo/climatemaster_diagnostics_dhw.html` provides synthetic DHW and diagnostics screens. `.github/workflows/climatemaster-demo.yaml` captures desktop and portrait-mobile screenshots and stores them as a 30-day Actions artifact.
- Frontend tests cover one, three, five, ten and twenty zones, stale states, native capacity, unbound zone activity, diagnostics and DHW rendering, plus mocked native service dispatch, bounds, duplicate pending suppression and failures. Visual test data is labeled synthetic.

### Runtime and verification

Baseline branch: `climatemaster-application`, based on `release/1.8.6-beta.1`; current manifest candidate is `1.8.6-beta.3`. Upstream `main`, release source and production Home Assistant remain unchanged. The production myUplink 1.8.5 configuration, 600-second polling, firmware retrieval, notifications-disabled state, downstairs-only Smart Home Zones and all existing entities were not changed.

Implementation and documentation checkpoint `f73ef0a760c930283d1dfa6ae1e258f965eb218e` passed the exact-commit validation: 40 Python regression tests, 11/11 frontend tests, compile/import, hassfest, and the Playwright screenshot job. Results: [Python/frontend run 46237684174](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684174), [hassfest run 46237684141](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684141), and [desktop/mobile screenshots 46237684156](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684156). Download its `climatemaster-synthetic-screenshots` artifact. These are synthetic browser visuals, not live HA acceptance.

HACS validation fails only on repository administration: GitHub Issues are disabled and the repository has no valid HACS topics ([HACS run 46237684161](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684161)). An owner/admin must enable Issues and add valid repository topics. No admin settings were changed. The HACS result does not indicate an integration code failure.

## Beta.3 phase baseline

| Phase | Work | Status / gate |
|---|---|---|
| A. Candidate release safety | Preserve 1.8.5 baseline and local patches; validate beta candidate and rollback | Development branch and beta.3 candidate preserved. Production install/restart remains owner-approved gate. |
| B. Equipment Model | Stable identities, explicit membership, cached capabilities, user-confirmed mappings, freshness | Minimal model and options workflow implemented; physical association is only as reliable as the explicit local selection. Real response coverage and migration still require verification. |
| C. Native entity provisioning | HVAC Equipment Device, native measurements, climate binding without duplicate climate controls | Parent model/measurement entities implemented. Child registry relationships, entity ID/history migration, and live platform validation remain unverified. |
| D. HVAC card | Dynamic zone list and desktop/mobile UX | Model-driven card supports capability-gated per-zone mode and target calls. Synthetic desktop and mobile captures and 17 frontend tests passed. No live HA acceptance. |
| E. Controls and synchronization | Equipment/zone controls, acknowledgments, loops, quotas | Per-zone controls implemented. Shared Heat/Cool coordination is pending. Physical commands require separate approval. |
| F. Domestic hot water | Native read-only screen and verified controls | Read-only native water_heater card implemented. Existing integration backend has writable native entity; shared target ownership/propagation and activity semantics remain unverified. |
| G. Diagnostics | Shared native diagnostic component | Read-only grouped card implemented from cached Equipment Model points. Not all compressor, energy and fault telemetry is mapped; absent values are labeled unavailable. History links require explicit native sensor selection. |
| H. Flexible dashboard deployment | Dedicated/existing dashboard placement, multi-destination, preview and safe merge | Not implemented. Native card picker/editor is the available placement path. No internal storage writes. |
| I. Upstairs and notifications | Firmware-gated upstairs zones; notifications later | Upstairs Smart Home Zones remains excluded and notifications stay disabled. |
| J. Hydronic | Three basement hydronic thermostats and radiant priority | Deferred until ClimateMaster is operational and validated. |
| K. Separate project | Campton Hills HVAC/predictive energy | Out of scope and separate. |

## Acceptance and release gates

1. Candidate Python tests, JavaScript tests, syntax checks, hassfest and package validation pass on an exact recorded commit.
2. Demonstrate card editor/picker, mobile layout and read-only five-zone rendering against fresh HA states. Confirm that stale/unavailable entities are labeled conservatively.
3. Finalize Equipment Model membership using verified downstairs configuration and verified native response links; do not promote room-name guesses to device relationships.
4. Preserve current entity IDs, unique IDs, recorder history, credentials, Smart Home Zones selection, firmware setting and 600-second interval through a reversible staging migration.
5. Present a specific install diff, file backup/rollback, migration instructions, and test report. Obtain approval before production install and Home Assistant restart.
6. Passively observe normal scheduled refreshes after installation. Do not force refresh or issue physical commands.
7. Obtain separate approval for physical equipment write tests.

## Recovery

For development rollback, revert the reviewed feature commits on `climatemaster-application`; leave `main` and `release/1.8.6-beta.1` unchanged. The development module is inert until its candidate is installed and its integration entry loads. Production rollback requires restoring the exact saved myUplink integration directory and prior config-entry options, validating configuration, and receiving explicit restart approval. Do not use broad HA restore unless narrow recovery fails.

## Reference links

- [Phase 4D release readiness and migration](PHASE4D.md)
- [Home Assistant device registry guidance](https://developers.home-assistant.io/docs/device_registry_index/)
- [Custom card and visual editor API](https://developers.home-assistant.io/docs/frontend/custom-ui/custom-card/)

## Verification checkpoint — 2026-11-29

Frontend and regression test source checkpoint: `c42e48714926433fc091b27109ec9452d88a1a19`. The branch workflow now runs the frontend suite on Node.js 22 and the existing Home Assistant Python suite. No pass is claimed yet: local process startup is failing, and the available GitHub Actions/status connector does not expose this branch's run. Confirm CI on this exact commit or a later reviewed commit before calling the milestone validated. Production has not been modified.


## Latest application control checkpoint — 2026-11-29

This checkpoint supersedes earlier read-only card wording above. HVAC zone controls are now present for explicitly mapped, fresh climate entities only. The card checks the entity's supported feature bits, supported HVAC modes, target step and min/max range before rendering actions. It sends one-zone climate service calls, prevents duplicate pending actions, shows a failure, allows retry, and waits for HA state rather than locally fabricating confirmation. Heat/Cool synchronization across the equipment group remains a backend task and is not implemented in the card. Fan and humidity writes remain omitted.

The synthetic test fixture provides an in-memory mock service implementation. No production service calls were made. The HVAC demo advertises synthetic feature attributes; diagnostics and DHW demos use synthetic cached entity state.

Exact implementation/test checkpoint: `d61e4a302beba19d088e2b348ae8ed0654973106`, manifest version 1.8.6-beta.3. Exact CI passed 40 Python tests and 17 frontend tests, syntax/import/compile checks, hassfest, and four desktop/mobile screenshot captures. [Validation](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644764), [hassfest](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644820), [screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46299644825). HACS remains blocked by repository Issues/topics settings only. No live HA or physical equipment was used.

Beta 3 release notes are in `docs/releases/1.8.6-beta.3.md`. It is a development candidate, not a published release. The repository integration does not expose a GitHub Release creation tool; do not claim a published pre-release.

## Reconciled validation evidence

The daily-review runs [validation](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991692), [Hassfest](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991690), [screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991682), and [HACS](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991705) checked out `23ed77031dc0cd7870ac9eed2fdba25fdeaa2b12`. The application branch through `79365a913412b4f8cd34b81a83d3bdf74fbfb361` adds documentation only after that SHA. Isolated Home Assistant acceptance remains pending. The next development milestones are CI-hosted isolated acceptance and mocked equipment synchronization, followed by capability validation and further regression coverage.

## Beta.5 remote development priority review — 2026-11-29

This current status supersedes the Beta.4 table below while retaining its architectural rationale. Candidate source is [`0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f`](https://github.com/JeffBasso/home-assistant-myuplink/commit/0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f). See the [acceptance matrix](CLIMATEMASTER_ACCEPTANCE_STATUS.md) for the complete evidence and deferred acceptance list.

| # | Implementation priority | Current result |
|---:|---|---|
| 1 | Isolated application/configuration/authenticated UI | Passed in isolated Core and authenticated synthetic HA frontend. |
| 2 | Equipment discovery, association and capabilities | Stable identity, explicit correction, durable capability inventory and independent freshness are implemented. Automatic cross-device proposals await reliable API/owner metadata. |
| 3 | Equipment mode synchronization | Supported HA-initiated Heat/Cool coordination, acknowledgment and recovery pass simulated regressions. External physical/app attribution and equipment-wide Off remain deferred. |
| 4 | HVAC controls | Standalone/grouped mode and setpoint controls are native-capability gated. Physical fan/humidity write support awaits verified source metadata. |
| 5 | DHW | Sparse-state and advertised native capabilities are guarded; ClimateMaster card is read-only. Shared target ownership and heat source await equipment evidence. |
| 6 | Diagnostics | Known native points and calculated loop differential preserve provenance. Unmapped compressor, energy and fault values await verified point metadata. |
| 7 | Dashboard integration | Native picker/editor and dedicated/existing/individual placement pass isolated acceptance; authenticated desktop/mobile screenshots are attached to the exact-SHA run. |
| 8 | Recorder and entity continuity | Synthetic SQLite/registry migration and rollback pass. Production-equivalent installation and old-file restoration are deferred owner acceptance, not development blockers. |
| 9 | Regression/upstream compatibility | 54 Python, 23 frontend and four isolated Core tests pass on HA Core 2026.11.3; Hassfest passes. HACS fails only on repository metadata requiring owner/admin action. |
| 10 | Release preparation | 1.8.6-beta.5 candidate is prepared and validated. Draft PR stays open/unmerged; publishing and production activation remain owner gates. |

The remote review found and corrected two frontend edge cases: future-dated DHW data was treated as fresh, and diagnostics lacked visible source/time context and an explicit unavailable history affordance. Focused regression coverage passes. No other remote-feasible acceptance item remains outstanding in the defined beta.5 scope.

### Deferred acceptance, not development blockers

- Obtain verified cross-device physical association metadata or owner-confirmed equipment membership for the two Glen Ellyn units.
- Verify myUplink fan/humidity write support, DHW shared target ownership and heating-source semantics, and missing diagnostics parameter mappings.
- Establish reliable attribution of physical iGate or app mode commands and safe equipment-wide Off semantics before enabling external synchronization.
- Execute production-equivalent HA migration/rollback in an owner-approved isolated copy and perform physical acceptance only after separate approval.
- Resolve HACS topics/Issues repository settings through the owner/admin.
- Reconcile unknown local work before any branch integration.

## Beta.4 architecture closure and Glen Ellyn staging

The staging scope, plans and final test results are in the [handoff](../HANDOFF.md). The [architecture closure](CLIMATEMASTER_ARCHITECTURE_CLOSURE.md) describes evidence for associations, independent freshness, persistent capability inventory, and the command and acknowledgment contract. Use the [staging playbook](CLIMATEMASTER_STAGING_ACCEPTANCE.md) and [live worksheets](CLIMATEMASTER_LIVE_ACCEPTANCE_WORKSHEET.md) for the owner-reviewed acceptance record.


## Current beta.5 acceptance checkpoint

Synthetic authenticated frontend, dashboard placement, SQLite Recorder continuity and rollback are accepted for this remote development phase. Production-equivalent migration/rollback is explicitly deferred acceptance and does not block remote development. Do not infer physical equipment behavior from synthetic tests. The current exact-SHA results and release gates are maintained in [acceptance status](CLIMATEMASTER_ACCEPTANCE_STATUS.md) and [HANDOFF](../HANDOFF.md).


## 2026-11-29 visual design restoration

The permanent source of truth is [HVAC UI Specification](design/HVAC_UI_SPECIFICATION.md). The reusable HVAC card now uses compact horizontal desktop/tablet rows and a dedicated phone row layout with equipment selection, native capability-gated temperature and humidity setpoints, operating-state rings, 2-second activity pulses, telemetry-driven fan animation and a native utilization gauge. Diagnostics and DHW share the dark-panel visual language while retaining provenance and read-only rules.

The authenticated synthetic HA screenshot matrix passed on code SHA f941700c48bd8ba45b5b5d7192cf19320e219b55 for all three pages at desktop 1720×1050, tablet 1024×1180 and phone 390×844. The five HVAC states and the phone fit/no-horizontal-overflow assertions passed. [All 10 screenshots](../actions/runs/46324353730/artifacts/15335297838) are submitted for owner acceptance. Owner visual acceptance is pending; do not finalize the next release candidate before approval.

The browser harness also observed 12 unclassified pageerror events during rendering and 3 during editor/interaction checks (message “Object”, empty stack). It cannot attribute these events to the card or Home Assistant shell, so the handoff keeps them visible for owner review. The original approved PNG bytes could not be read from the supplied local paths in this GitHub-only session. The [reference folder](design/references/README.md) tracks this remaining asset handoff; no replacement images were made.
