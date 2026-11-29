# Glen Ellyn ClimateMaster application roadmap

Updated 2026-11-29. This is the active development roadmap for the Glen Ellyn ClimateMaster application. It excludes the separate Campton Hills HVAC and predictive energy management project.

## Scope and operating boundaries

- Two Glen Ellyn ClimateMaster geothermal units, each expected to serve five iGate thermostats; confirm membership from explicit native relationships or owner-confirmed inventory.
- Domestic hot water and shared equipment diagnostics use the existing myUplink integration coordinator and native entities.
- Three independent basement hydronic thermostats remain in the equipment inventory only. Their entities, controls, dashboards, and radiant-over-forced-air priority are deferred until the ClimateMaster application is operational and validated.
- No master thermostat or new environmental control loop. Factory equipment remains responsible for compressor allocation, DHW priority, equipment protection, and actual environmental control.
- The Equipment Model may reference entities from any Home Assistant integration. Implement only the ClimateMaster-specific minimum needed now; do not create a general-purpose framework.
- Keep the existing 600-second myUplink interval, firmware retrieval enabled, notifications disabled, and downstairs-only Smart Home Zones configuration until its separate firmware gate is resolved.

## Current checkpoint

### Read-only HVAC card — implemented on development branch, awaiting CI

Branch: `climatemaster-application`, based on `release/1.8.6-beta.1`. Development manifest is advanced to `1.8.6-beta.2`.

New source:
- `custom_components/myuplink/frontend.py` serves and registers the integration-shipped module using Home Assistant's async static path API.
- `custom_components/myuplink/frontend/climatemaster_hvac_card.js` registers `custom:climatemaster-hvac-card`, adds it to the card picker, provides a visual editor, and consumes Home Assistant entity states only.
- `tests/frontend/climatemaster_hvac_card.test.mjs` covers card registration, five-zone rendering, stale data, native percent-only capacity and read-only behavior.
- `.github/workflows/phase4-validation.yaml` includes the development branch, JavaScript syntax validation and Node test runner.

The card's initial screen is compact and responsive. It displays selected thermostat temperatures, RH, native active setpoint and HVAC mode; actual `hvac_action`; equipment availability, reported mode, actual fan telemetry, and native capacity only when it is fresh and explicitly percent. Stale/unavailable readings are withheld. It makes no API requests and issues no Home Assistant service calls. Selecting a row opens its native More Info view. Physical command controls are intentionally absent in this read-only milestone.

At present, the user selects the thermostat climate entities and optional equipment sensors in the visual card editor. This requires no YAML. This is a temporary binding because device registry inspection found that the five deployed template climates have no associated device; a trustworthy equipment-to-zone association cannot be inferred from the registry. The existing package has a verified downstairs membership list. The Equipment Model should use that verified membership or a future explicit relationship, and the card's selector should move to automatic population when that model is implemented. Do not claim discovery-driven population before then.

State evidence observed on 2026-11-29: all five existing climate entity IDs were present, but their last reported timestamps were older than the card freshness window. Their values were treated as stale, not as live acceptance evidence. Production remains on myUplink 1.8.5; the development card has not been installed or visually verified in the production frontend.

## Phases

| Phase | Work | Status / gate |
|---|---|---|
| A. Candidate release safety | Preserve 1.8.5 baseline and local patches; validate 1.8.6-beta candidate and rollback | Candidate available. Production file-level rollback and user approval still gate install/restart. |
| B. Equipment Model | Discovery reconciliation, stable equipment identity, verified memberships, capabilities, native entity bindings, ownership, freshness and user-confirmed links | Next backend milestone. Do not infer relationships from room names or shared readings. |
| C. Native entity provisioning | HVAC Equipment Device / Parent Device and verified Child Devices; bind current native iGate climate entities where sufficient; preserve current Template Climate entities until history and identity migration are proven | Not implemented in candidate. Registry relationships need a dedicated migration test. |
| D. HVAC card acceptance | Use Equipment Model to populate all five downstairs zones; verify current values, activity, native capacity, fan and equipment availability at desktop and 360–430 px mobile width | Current read-only card code exists; CI, live fresh data and visual acceptance remain outstanding. |
| E. Controls and synchronization | Shared safe command path; enabled-zone Heat/Cool change; Off stays Off; independent setpoints; acknowledgments, loop prevention, quota pacing | Not started. Requires code review and separate approval before physical write tests. |
| F. Domestic hot water | Native supported water-heater abstraction/control and read-only card from verified points; fully independent of HVAC mode synchronization | Capability inventory exists; implementation and command ownership verification pending. |
| G. Diagnostics | Reusable equipment operation, geothermal loop, compressor, air delivery, DHW, energy and fault view with recorder history | Existing shared diagnostics dashboard exists; reuse its native sources and validate on live telemetry before migration. |
| H. Flexible dashboard deployment | Dedicated dashboard, existing dashboard tabs, individual card placement or no dashboard; visual workflow preserving user layout | Defer until reusable cards and Equipment Model are accepted. Do not manipulate internal storage. |
| I. Upstairs and notifications | Upstairs zone discovery only after firmware upgrade; notifications only in later phase | Intentionally deferred; no upstairs-specific implementation. |
| J. Hydronic | Inventory three independent thermostats; later independent radiant heating, radiant priority over basement forced air | Deferred until ClimateMaster application operational and validated. |
| K. Separate project | Campton Hills HVAC and predictive energy management | Separate project and equipment model; do not cross-link. |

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
