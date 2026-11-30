# ClimateMaster beta.5 visual restoration acceptance

Beta.5 code baseline: [0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f](https://github.com/JeffBasso/home-assistant-myuplink/commit/0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f). Current visual code SHA: [f941700c48bd8ba45b5b5d7192cf19320e219b55](https://github.com/JeffBasso/home-assistant-myuplink/commit/f941700c48bd8ba45b5b5d7192cf19320e219b55). GitHub Actions on Ubuntu 24.04, Python 3.14.2, Node.js 22, Home Assistant Core 2026.11.3, frontend 20261028.8 and Chromium passed 54 Python tests, 26 frontend tests, four isolated Core cases, compile/import and JS syntax checks on the visual SHA. The authenticated same-origin Lovelace browser used simulated equipment and mocked writes. It rendered HVAC, DHW and diagnostics, checked unavailable data, opened the native card picker and HVAC visual editor, and dispatched a simulated mobile climate action. Core also checked dashboard placement and preservation, options reload, registry identity and SQLite Recorder continuity. Five pytest warnings were reported. [Exact-SHA validation and screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998895) · [Desktop, mobile and native-editor screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998895/artifacts/15332130347)

[Hassfest passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998904). The [synthetic browser demo passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998883). [HACS validation failed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998928) on repository metadata: required topics are absent and Issues are disabled. Correcting repository settings is an owner/admin task. No physical equipment, production HA, or live API writes were used.

## Ten implementation priorities

| # | Priority | Status | Evidence / remaining acceptance |
|---:|---|---|---|
| 1 | Isolated application load, configuration and authenticated frontend | Passed for beta.5 baseline; new visual matrix pending | Prior authenticated UI baseline passed. This session extends it to desktop/tablet/phone for all three pages and five HVAC operating states; wait for exact-SHA Actions evidence. |
| 2 | Equipment discovery, association evidence and capability inventory | Passed for remote implementation | Stable native device/zone identities, durable capability inventory and manual confirmation/correction are implemented. Automatic cross-device proposals require reliable physical relationship metadata; the API evidence reviewed does not provide it. |
| 3 | Equipment mode synchronization and acknowledgment | Passed for supported HA-originated commands | Per-equipment serialization, no feedback writes from polled state, Off/setpoint preservation, partial/conflict status, timeout and fresh-snapshot retry are regression tested. External iGate/app initiator attribution and equipment-wide Off remain deferred pending reliable source/intent and command semantics. |
| 4 | HVAC standalone and grouped controls | Passed for advertised native HA capabilities | Mode, per-zone Off and setpoint controls are gated by fresh native feature/range data. No myUplink fan/humidity writes are enabled without verified source metadata. |
| 5 | Domestic hot water | Passed for current capability-gated native mapping; card remains read-only | Sparse points and bounded advertised native controls are covered. Shared target ownership and heat-pump/resistance semantics need actual equipment evidence. |
| 6 | Diagnostics and telemetry | Passed for mapped points | Native source and measurement time are now shown; history tiles are actionable only when matched native sensors are configured. Calculated loop differential retains formula/provenance. Missing compressor, energy and fault mappings remain deferred until verified. |
| 7 | Dashboard setup, placement and responsive use | Core placement passed; design acceptance pending | Dedicated/existing placement is covered. The restored design requires authenticated HVAC/Diagnostics/DHW screenshots at desktop/tablet/phone and owner visual approval before release-candidate finalization. |
| 8 | Entity identity and Recorder continuity | Passed for the remote synthetic migration scope | SQLite history, stable IDs and device links survive options reload and synthetic rollback. Production-equivalent restart and previous-file restoration are deferred acceptance, not a development blocker. |
| 9 | Regression consolidation and upstream compatibility | Passed for the pinned environment | 54 Python, 23 JavaScript and four Core tests pass against Home Assistant 2026.11.3; Hassfest passes. HACS metadata checks fail as noted above. |
| 10 | Release-candidate preparation | Passed for beta.5 source preparation | Manifest and cache-busted card URL are 1.8.6-beta.5. PR #1 remains draft and unmerged; no tag, publication or production installation was made. |

## Consolidated acceptance matrix

| Requirement | Status | Evidence / next action |
|---|---|---|
| Remote branch checkpoint and PR base preservation | Passed | Branch head tested at `0c8b8f4`; PR #1 remains open/draft against `climatemaster-application` at `79365a9`. |
| Local staged/unstaged/unpushed state | Deferred before integration | GitHub-only work cannot inspect local files. Reconcile local state when a functioning checkout is available. |
| Native device-to-zone evidence, manual group confirmation and correction | Passed | Native Smart Home Zone membership is surfaced by device ID and zone ID; Options Flow is explicit and correctable. |
| Automatic physical grouping proposals | Deferred acceptance | Do not infer across devices. Revisit if myUplink or owner inventory provides reliable cross-device evidence. |
| Durable capability inventory and independent freshness | Passed | Persisted support records distinguish current availability and verified write support; parameter and zone freshness are separate. |
| HA-originated Heat/Cool synchronization, individual Off and setpoint preservation | Passed | Simulated native climate service regressions and Core confirmation checks. |
| Physical/app mode initiator attribution and equipment-wide Off | Deferred acceptance | Requires source, intent, order and safe equipment-Off semantics from API/firmware evidence. Polled changes never trigger writes. |
| HVAC fan/humidity from myUplink | Deferred acceptance | Expose only when verified native capability/write metadata is available. Native HA capabilities are honored where present. |
| DHW shared setpoint ownership and heat source | Deferred acceptance | Need actual parameter/equipment evidence; ClimateMaster DHW card remains read-only. |
| Diagnostics compressor, energy and fault mappings | Deferred acceptance | Need verified point IDs, meanings, units and provenance; no efficiency estimate is fabricated. |
| Authenticated frontend and editor/picker | Passed | Synthetic authenticated HA instance; screenshots linked above. |
| Dashboard dedicated/existing/individual placement | Passed | Isolated Core Lovelace configuration API tests preserve unrelated views. |
| Synthetic Recorder/entity migration and rollback | Passed | SQLite Recorder and registry continuity through options reload/rollback. |
| Production-equivalent migration/rollback with Glen Ellyn config | Deferred acceptance; not blocking remote development | Requires owner-authorized staging copy and previous integration tree. Preserve Template Climate entities until that acceptance. |
| Physical HVAC/DHW/diagnostics validation | Not executed | Requires separate live equipment access and owner authorization. Upstairs Smart Home Zones remains firmware-gated. |
| HACS repository metadata | Failed | Repository topics and Issues configuration need owner/admin changes. |
| Production install, HA restart, firmware, physical commands, PR merge and release publication | Not executed | Remain separate owner approval gates. |

The production-equivalent migration/rollback, live equipment evidence and HACS repository settings are deferred acceptance items. They do not block further remote development or preparing this candidate for owner review.


## Visual restoration and acceptance status

- Permanent design rules: [HVAC UI Specification](design/HVAC_UI_SPECIFICATION.md).
- HVAC, Diagnostics and DHW design implementation: in progress on the remote branch.
- Authenticated screenshot matrix: **captured and automated checks passed** on f941700c48bd8ba45b5b5d7192cf19320e219b55 (desktop 1720×1050, tablet 1024×1180, phone 390×844; all three pages; HVAC heat/cool/idle/off/unavailable). [10-image artifact](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324353730/artifacts/15335297838). The phone view asserts all five rows fit and the page does not scroll horizontally.
- Owner screenshot review: **pending**. Do not mark visual acceptance passed or finalize the release candidate before approval.
- Original approved PNG bytes in docs/design/references/: pending import because this GitHub-only session cannot read the supplied local Windows paths. No substitute artwork is used.
- Production and physical evidence: not executed; no production access or physical equipment commands.


### Authenticated browser signal

The HA test shell produced 12 pageerror events while rendering and 3 during editor/interaction checks with message “Object”, empty names and empty stacks. The screenshot workflow records only traceable browser exceptions as failures because these events contain no source/location. Treat them as unclassified and inspect during owner review; do not claim that the harness proved them harmless. The authenticated cards, editor, mocked command and screenshots completed successfully.


#### Screenshot evidence matrix

| Page / evidence | Desktop 1720×1050 | Tablet 1024×1180 | Phone 390×844 | State / review |
| --- | --- | --- | --- | --- |
| HVAC | Captured | Captured | Captured | One synthetic five-zone view includes heat, cool, idle, off and unavailable; phone fit and no horizontal scrolling passed. Owner review pending. |
| Diagnostics | Captured | Captured | Captured | Authenticated synthetic Home Assistant page. Owner review pending. |
| Domestic Hot Water | Captured | Captured | Captured | Authenticated synthetic native water-heater state, read-only. Owner review pending. |
| Native card editor | Captured | — | — | Authenticated card picker/editor screenshot. |

All images are in the [authenticated artifact](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324353730/artifacts/15335297838). This is visual UI evidence only, not physical equipment validation.
