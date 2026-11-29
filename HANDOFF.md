# Engineering handoff

Updated 2026-11-29. Current source baseline is **myUplink 1.8.6-beta.5**; the responsive visual restoration is implemented and awaiting owner screenshot acceptance.

## Repository checkpoint

- Repository: [`JeffBasso/home-assistant-myuplink`](https://github.com/JeffBasso/home-assistant-myuplink).
- Isolated remote branch: [`engineering/climatemaster-remote-development`](https://github.com/JeffBasso/home-assistant-myuplink/tree/engineering/climatemaster-remote-development).
- User-supplied session checkpoint `f910b90c7f3dcba7be16ee7a585c5d1a41e30a43` is verified in the current branch ancestry. The beta.5 code candidate is [`0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f`](https://github.com/JeffBasso/home-assistant-myuplink/commit/0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f).
- Draft [PR #1](https://github.com/JeffBasso/home-assistant-myuplink/pull/1) remains open and unmerged against `climatemaster-application` at `79365a913412b4f8cd34b81a83d3bdf74fbfb361`. The target branch was not moved.
- Local staged/unstaged/unpushed state is unknown because this session used GitHub only. Reconcile it before integration; it does not block this remote development phase.
- No production Home Assistant or physical equipment was accessed. CI used synthetic devices and mocked writes. No release was published.

## Current implementation

- Stable native device/zone identities, explicit equipment membership and correctable Options Flow selection remain the association boundary. The API evidence does not support inferred physical groups across devices.
- Durable capability inventory, current availability, write authorization and independent zone/parameter freshness remain separate.
- HA-originated Heat/Cool changes are serialized per equipment, acknowledge from later telemetry, preserve other Off zones and independent setpoints, and report failure/conflict/expiry without feedback writes. Physical iGate/app changes remain observational until source and intent can be attributed reliably.
- HVAC card supports standalone or grouped native thermostat controls gated by HA feature metadata. myUplink fan/humidity writes remain disabled without verified API evidence.
- Existing native water-heater controls are sparse-data and capability gated. The ClimateMaster DHW card remains read-only pending shared target ownership and heat-source evidence.
- Diagnostics show known native data and now display source device and measurement timestamp. Unmapped compressor/energy/fault telemetry remains unavailable; loop differential is explicitly calculated with provenance.
- Dashboard picker/editor, dedicated dashboard and existing-view placement are covered by isolated Core/authenticated synthetic frontend checks. Unrelated dashboard data is preserved.
- beta.5 corrects DHW future-timestamp freshness and makes unconfigured diagnostics history links visibly disabled.

## Exact-SHA validation

The exact code candidate `0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f` passed GitHub Actions on Ubuntu 24.04, Python 3.14.2, Node.js 22, HA Core 2026.11.3, frontend 20261028.8 and Chromium:

- 54 Python unit/regression tests.
- 23 frontend tests.
- Four isolated Core cases passed (5 warnings).
- Compile/import and JS syntax checks passed.
- Signed-in isolated HA frontend rendered HVAC, DHW and diagnostics at desktop/mobile sizes; unavailable state, native picker and HVAC editor were checked. A mocked mobile climate action was dispatched.
- Core Lovelace tests covered dedicated/existing placement. SQLite Recorder history, entity IDs and device relationships survived synthetic options reload/rollback.
- [Exact validation run and screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998895) · [Screenshot artifact](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998895/artifacts/15332130347)
- [Hassfest passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998904). [Synthetic demo passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998883).
- [HACS failed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998928) because required repository topics are absent and Issues are disabled. This requires owner/admin repository settings.

## Ten-priority outcome and deferred acceptance

The detailed matrix is [docs/CLIMATEMASTER_ACCEPTANCE_STATUS.md](docs/CLIMATEMASTER_ACCEPTANCE_STATUS.md); the roadmap summarizes all ten implementation priorities. Production-equivalent migration/rollback is explicitly **deferred acceptance**, sufficient synthetic Recorder/entity evidence meets this remote phase, and production-copy unavailability is not a development blocker.

Next acceptance requiring external evidence:

1. Owner-confirm physical membership for the two equipment units and ten thermostats; keep downstairs/upstairs and firmware constraints as recorded.
2. Provide native metadata or authorized observation for myUplink fan/humidity, DHW shared target and heating source, and missing diagnostics parameter mappings.
3. Establish attributable physical iGate/app mode command source, intent and order plus safe equipment-wide Off semantics before enabling external synchronization.
4. When staging is authorized, preserve and compare the existing integration files/options, Template Climate entities, automation/dashboard references and Recorder data through candidate install and previous-version rollback.
5. Owner/admin resolves HACS repository topics/Issues metadata.
6. Reconcile local worktree state before integration. Keep PR draft until review; merge, production installation/restart, physical commands, firmware, repository settings changes and release publication remain separately gated.

## Prior test-attribution correction

The earlier daily-review runs `46300991692`, `46300991690`, `46300991682` and `46300991705` checked out `23ed77031dc0cd7870ac9eed2fdba25fdeaa2b12`, not `cca69115c20e97ee2f7fd8f14e0799b94d3250fd`. Commits through `79365a913412b4f8cd34b81a83d3bdf74fbfb361` after the tested SHA were documentation-only. Keep later docs-only commit attribution separate from tested source SHA.

## Recovery and next action

No production changes exist to roll back. For later approved staging, preserve the complete existing integration directory and options, perform a narrow file-level restore on failure, validate configuration, and restart only with the separate approval. Do not remove Template Climate entities before continuity acceptance.

Next action: owner reviews draft PR #1 and deferred acceptance requirements. Keep the beta.5 candidate and PR unmerged while local branch ownership, HACS metadata and live acceptance are resolved.

## 2026-11-29 approved HVAC design restoration checkpoint

The new source of truth is [docs/design/HVAC_UI_SPECIFICATION.md](docs/design/HVAC_UI_SPECIFICATION.md), covering the desktop/phone responsive HVAC card and matching Diagnostics/DHW page language. The remote implementation restores compact horizontal desktop zone rows, a dedicated portrait row layout with stacked temperature/RH and separate target controls, equipment mode/selection, operating-state rings and animation, native capability gating, and matching dark panels for diagnostics and read-only DHW. Backend safety and command flow stay unchanged.

The exact source SHA and authenticated screenshot matrix for this work will be added after GitHub Actions completes. Required evidence: desktop, tablet and phone screenshots of all three authenticated HA views; five HVAC states on one synthetic equipment view; picker/editor and one mocked action. No physical validation is represented. Owner visual acceptance is required before finalizing the next release candidate.

The two supplied original PNGs were not readable from the local Windows paths in this GitHub-only session because the local/browser runtime was unavailable. docs/design/references/README.md records the asset handoff. Import the unchanged originals before claiming that the design reference archive is complete.


## Authenticated visual checkpoint — 2026-11-29

- Tested code SHA: [f941700c48bd8ba45b5b5d7192cf19320e219b55](https://github.com/JeffBasso/home-assistant-myuplink/commit/f941700c48bd8ba45b5b5d7192cf19320e219b55). The later documentation checkpoint is separate and does not change tested code.
- Permanent design authority: [HVAC UI Specification](docs/design/HVAC_UI_SPECIFICATION.md). The HVAC card now has compact desktop/tablet rows and a dedicated portrait layout with stacked current temperature/RH, independent per-zone power, temperature and capability-gated humidity step controls, equipment selection and Heat/Cool controls, state rings, 2-second activity pulse, telemetry-driven fan rotation and native percent utilization gauge. The same dark panel, typography, spacing and availability language is applied to Diagnostics and read-only DHW. Backend/coordinator safety and command path are unchanged.
- The authenticated HA staging run [46324353730](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324353730) passed 54 Python tests, 26 frontend regression tests, four isolated Core cases, compile/import/JavaScript syntax and the authenticated frontend. It captured 10 images in the [screenshot artifact](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324353730/artifacts/15335297838): HVAC, Diagnostics and DHW at desktop 1720×1050, tablet 1024×1180 and phone 390×844, plus the native card editor. The phone run verified five zone rows fit and no horizontal page overflow. Writes were mocked; all data was synthetic.
- The [synthetic browser demo](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324353737) and [Hassfest](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324359098) passed. The [HACS check](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324359220) still fails for repository topics/Issues settings requiring owner/admin action.
- The isolated HA frontend emitted 12 pageerror events during page capture and 3 during editor/interaction checks with message “Object” and an empty stack. The test harness could not attribute these events; only traceable browser exceptions fail the test. The page, card picker/editor, screenshots and mocked control completed. Include these unclassified harness signals in owner review rather than labeling them application defects or ignoring them as proven harmless.
- Owner visual acceptance remains pending. Keep PR #1 draft and do not finalize a release candidate until the owner reviews the screenshots. The two original approved PNG files could not be read from their supplied local Windows paths in this GitHub-only session; [reference asset README](docs/design/references/README.md) tracks the exact file handoff. No substitute images were created.
- No production Home Assistant, live API write, or physical equipment was accessed. Production and Glen Ellyn acceptance remain unexecuted.
