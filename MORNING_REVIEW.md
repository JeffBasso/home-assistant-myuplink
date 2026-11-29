# Glen Ellyn ClimateMaster engineering review

Updated 2026-11-29. **1.8.6-beta.5** is prepared on the isolated remote branch in [draft PR #1](https://github.com/JeffBasso/home-assistant-myuplink/pull/1). It remains open and unmerged.

The candidate corrects DHW future-dated freshness and improves diagnostics with native source/time provenance and clear history-link availability. Existing equipment grouping, capability tracking, safe HA-originated mode coordination, HVAC/DHW/diagnostics cards and dashboard placement are covered by regression and isolated Home Assistant acceptance.

Exact tested source SHA: [`0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f`](https://github.com/JeffBasso/home-assistant-myuplink/commit/0c8b8f4a09aaa7854460d7c179d42f5f0d290d2f). Actions passed 54 Python tests, 23 frontend tests, four isolated Core cases, compile/import, JS syntax and Hassfest. Authenticated desktop/mobile and editor screenshots are in the [exact-SHA artifact](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46314998895/artifacts/15332130347). The synthetic browser demo also passed.

HACS validation failed because the fork lacks required topics and has Issues disabled. That setting is an owner/admin action. Production-equivalent Recorder/old-version migration, physical equipment behavior, external mode attribution, missing DHW/diagnostic metadata and actual group membership are deferred acceptance requirements; they do not block further remote development. No production HA or physical equipment was accessed, and no release was published.

See [acceptance matrix](docs/CLIMATEMASTER_ACCEPTANCE_STATUS.md), [roadmap](docs/CLIMATEMASTER_ROADMAP.md) and [handoff](HANDOFF.md).

## 2026-11-29 visual design review update

The owner-directed design baseline is documented in [docs/design/HVAC_UI_SPECIFICATION.md](docs/design/HVAC_UI_SPECIFICATION.md). The shared HVAC card is being restored for desktop and phone; Diagnostics and DHW are being brought into the same visual system while preserving data provenance and read-only/capability boundaries. The exact authenticated screenshots and owner acceptance are pending on the new implementation checkpoint. Do not finalize the release candidate before that review. Original reference PNG import is also pending because this GitHub-only session cannot read the local attachment paths.


## 2026-11-29 visual acceptance checkpoint

The approved responsive visual restoration is implemented on code SHA [f941700c48bd8ba45b5b5d7192cf19320e219b55](https://github.com/JeffBasso/home-assistant-myuplink/commit/f941700c48bd8ba45b5b5d7192cf19320e219b55) and its authenticated, synthetic Home Assistant evidence is available in the [10-image artifact](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324353730/artifacts/15335297838). It covers HVAC, Diagnostics and DHW at desktop/tablet/phone sizes, with five HVAC states; the phone check passed the five-row fit/no-horizontal-scroll assertions. Exact test results and unclassified harness pageerror events are recorded in [HANDOFF.md](HANDOFF.md). Owner visual approval is still required before finalizing the release candidate. The original PNG import to docs/design/references remains pending because the remote GitHub session cannot read the provided local file paths.
