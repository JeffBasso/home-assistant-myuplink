# Engineering handoff

Updated 2026-11-29. Current candidate **1.8.6-beta.4**, Glen Ellyn ClimateMaster.

## Repository checkpoint

- Repository `JeffBasso/home-assistant-myuplink`. Original application branch `climatemaster-application` remained at `79365a913412b4f8cd34b81a83d3bdf74fbfb361` during this session.
- Mode B remote branch `engineering/climatemaster-remote-development` starts at that exact SHA. Local shell setup previously failed and this session has no attached worktree. Local changes and unpushed commits are unknown. Reconcile before integrating. The fork has Issues disabled, so the roadmap and this handoff track open work.
- Production remains on the existing patched integration. The session used public GitHub source, GitHub Actions, synthetic equipment and disposable test Core fixtures.

## Prior checkpoint verification

Exact implementation SHA [`df7f2b8ac891ea1a1b44d8c101369316213ccf83`](https://github.com/JeffBasso/home-assistant-myuplink/commit/df7f2b8ac891ea1a1b44d8c101369316213ccf83). The close commit records this evidence separately.

- GitHub-hosted Ubuntu 24.04, Python 3.14.2, Node.js 22 and Home Assistant Core 2026.11.3. The workflow passed 51 Python regressions, 20 frontend tests, three isolated Core tests, compile/import and JavaScript syntax checks. The Core tests cover headless and frontend setup, the card asset route, native setpoint and grouped mode service with simulated telemetry, Options Flow reload and registry continuity, unload, and native dashboard placement. [Validation run 46303298827](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46303298827)
- Chromium verified mode selection and a setpoint change against simulated equipment, and checked viewport fit for HVAC, DHW and diagnostics at desktop and mobile sizes. Four screenshots were uploaded. [Browser run 46303298809](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46303298809) · [Screenshot artifact](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46303298809/artifacts/15327340687)
- Hassfest passed. HACS reported 2 of 10 checks failed because valid topics are missing and Issues are disabled. [Hassfest](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46303298792) · [HACS](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46303298802)

The browser demonstrations use synthetic equipment. Isolated Core exercised the integration and native dashboard persistence. The prior checkpoint left authenticated dashboard rendering and production hardware acceptance open. The current closure results appear below.

The previous daily-review workflow runs [validation](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991692), [Hassfest](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991690), [screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991682), and [HACS](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46300991705) checked out `23ed77031dc0cd7870ac9eed2fdba25fdeaa2b12`. The earlier handoff incorrectly attributed those runs to `cca69115c20e97ee2f7fd8f14e0799b94d3250fd`. The intervening changes through `79365a913412b4f8cd34b81a83d3bdf74fbfb361` were documentation-only. The older screenshot job captured images without asserting rendering. Interactive validation in this session found and corrected demo loading and syntax defects.

## Prior checkpoint implementation

- Native equipment mode coordination runs through the HA climate service entry point on integration-owned zones. Per-equipment locks serialize requests and reuse the existing API write throttle. Fresh, complete, unique membership and supported modes are preflighted. Other Off zones and target temperatures stay in place. Failed or uncertain dispatch stops and waits for new telemetry. Groups with external climate bindings are gated pending verified write ownership.
- The HVAC card resolves integration-owned climates by stable registry identity, honors explicit external bindings, and supports standalone thermostat selection. Native feature bits, mode options and reported target ranges/steps govern controls. An isolated test confirms the native thermostat target and Heat/Cool service calls with simulated equipment and registry identity continuity.
- Existing native water heater entities use verified per-point capabilities. ClimateMaster DHW remains read-only pending shared target propagation and heat-source ownership evidence. No new point meanings were inferred.
- Geothermal loop differential is calculated from finite, fresh values with matching known temperature units, preserving source IDs and timestamps. Compressor, energy and fault categories remain unavailable where mappings are unverified.
- Home Assistant handles a single reload on Options Flow completion. Headless Core loads the integration, and configured frontend Core serves the candidate card module. Native Lovelace placement and separate synthetic browser behavior are tested.
- Beta.4 versions the cacheable card URL. [Draft staging and rollback](docs/releases/1.8.6-beta.4.md) describes exact file/options recovery.

## Prior checkpoint gates

1. **Before integration:** Review the fork comparison, reconcile any local/unpushed work, and verify the final documentation checkpoint and its tested implementation SHA. Retain the original application branch until reviewed.
2. **Application validation:** On an approved isolated staging instance, load the card picker/editor, exercise the mapped thermostat in a representative authenticated dashboard, and compare desktop and mobile layouts. Record the exact candidate SHA and captured evidence.
3. **Equipment and capability evidence:** The owner supplies verified physical group membership and sanitized native metadata for external climate write ownership, myUplink fan/humidity settings, DHW targets and heating sources, and unmapped compressor/energy/fault points. Keep upstairs Smart Home Zones excluded until the firmware gate. Use separately authorized physical tests for write acknowledgment and equipment behavior.
4. **Migration:** Preserve existing Template Climate entities. On the approved staging copy, compare stable IDs, unique IDs, registry relationships and Recorder history before and after migration and rollback. The current simulated test covers registry continuity only.
5. **Repository and production gates:** HACS topics and Issues need owner/admin action. Production installation, restart, commands, firmware, external HA handoff changes and release publication need approval for the specific action and target.

## Recovery

Keep the production 600-second poll interval, firmware retrieval, notifications-disabled state and current downstairs device selection. Before approved activation, verify a file-level backup of the complete integration tree and the prior config-entry options. To roll back, restore the tree and options, validate configuration, restart only with separate approval, and verify entity IDs and Recorder history. Keep the prior branch and backup until the approved validation passes.

## Architecture closure and staging acceptance — 2026-11-29

Draft [PR #1](https://github.com/JeffBasso/home-assistant-myuplink/pull/1) remained open and unmerged. Its starting head was `f910b90c7f3dcba7be16ee7a585c5d1a41e30a43`. The base remained `79365a913412b4f8cd34b81a83d3bdf74fbfb361`. The local shell failed before Git could run, so staged, unstaged and unpushed work remains unknown. The assigned Mode B branch advanced by ordinary commits.

Exact candidate [`a57b1388753be32d05218eeb413334a3847bbd6f`](https://github.com/JeffBasso/home-assistant-myuplink/commit/a57b1388753be32d05218eeb413334a3847bbd6f). GitHub-hosted Ubuntu 24.04 with Home Assistant Core 2026.11.3, Python 3.14.2, Node.js 22 and Chromium passed **54 Python regressions, 21 frontend tests and four isolated Core cases**. The signed-in dashboard used simulated equipment. It verified all three card types, unavailable presentation, a native climate command on mobile, native picker entries and the HVAC visual editor. The separate SQLite Recorder case verified historical samples, stable registry IDs and relationships through options reload and rollback. [Validation](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906310) · [Authenticated desktop, mobile and editor screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906310/artifacts/15330385467)

[Hassfest passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906332) and the [separate synthetic browser demo passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906324). [HACS failed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906325) on fork topics and disabled Issues. The starting checkpoint [CI](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46303463312) was also verified.

Durable capability discovery, independent freshness and native association provenance are now exposed on the Equipment Model. Native grouped mode commands have observable acknowledgment, expiry and a fresh-snapshot retry gate. Polled external mode changes never cause a write. Physical multi-device grouping, external command attribution and equipment-wide Off require native evidence.

The [acceptance matrix](docs/CLIMATEMASTER_ACCEPTANCE_STATUS.md) records passed, failed, blocked and unexecuted work. Use the [staging playbook](docs/CLIMATEMASTER_STAGING_ACCEPTANCE.md) and [live worksheets](docs/CLIMATEMASTER_LIVE_ACCEPTANCE_WORKSHEET.md). An authorized staging copy with the previous files, Recorder, registries, Template Climate entities, automations and dashboards is needed to prove production-equivalent restart and rollback. The next step is owner-approved staging data and review, ahead of any separately approved physical rollout.
