# Engineering handoff

## Baseline reviewed on 2026-11-29

- Repository: `JeffBasso/home-assistant-myuplink`. Application branch: `climatemaster-application`, identified by the roadmap and recent application and test commits. The remote tip reviewed was `9747da1bf074ed90ed0c32abb040cc90f2f9f5fe`, which fixes line breaks in the mocked service tests. The manifest at that SHA declares `1.8.6-beta.3`. The documentation branch `docs/daily-engineering-workflow` starts at that SHA.
- `main` is the upstream 1.8.5 baseline at `490085d5d2c31765662e0ddd6394936898e35036`. The roadmap identifies `release/1.8.6-beta.1` as the application base. `phase4-candidate` holds the earlier validation work.
- The local checkout, dirty paths, unpushed commits and in-flight task in the concurrent development session are **pending reconciliation**. This checkpoint used the remote repository.
- GitHub search returned no fork issues or open pull requests at review. The release records report fork Issues disabled and missing HACS topics. Confirm current availability with the owner. Repository administration is outside this assignment.

## Implementation and evidence

- The reviewed branch contains the cached Equipment Model, explicit equipment/zone configuration, native model and measurement entities, and the HVAC, DHW and diagnostics cards. The application guide at the reviewed SHA describes single-zone power and temperature commands via native Home Assistant climate services for eligible mapped climate entities. DHW and diagnostics cards are read-only. Service test changes are mocked. The [application guide](docs/CLIMATEMASTER_APPLICATION.md) documents observed behavior and remaining limits.
- The [roadmap](docs/CLIMATEMASTER_ROADMAP.md) records 40 Python and 11 frontend tests passing at `f73ef0a760c930283d1dfa6ae1e258f965eb218e`. GitHub job results for the roadmap's linked [validation](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684174), [hassfest](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684141) and [synthetic screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684156) were successful. [HACS](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46237684161) failed. The roadmap attributes that failure to repository metadata.
- **Pending reconciliation:** Exact-tip automated results for `9747da1` were unavailable through the checked status and PR-run queries. The 19-commit delta after the historical checkpoint includes frontend source and test changes. Carry forward the older results only as historical evidence. The older [morning review](MORNING_REVIEW.md) and [HA handoff patch](docs/patches/climatemaster_handoff_application_checkpoint.patch) describe earlier beta.2/read-only checkpoints. The roadmap also contains dated status that predates the latest controls. Verify current control scope, registry behavior, open defects and run links before updating those summaries.
- The roadmap and application guide leave equipment-wide command coordination and acknowledgment, verified physical membership and fresh telemetry, registry/history migration, DHW write ownership, remaining diagnostic mappings and supported dashboard placement open. Confirm their latest state with the active development session before changing priorities. Synthetic test data and screenshots do not establish live acceptance.

## Deployment and recovery

The last recorded production baseline is the locally patched myUplink 1.8.5 setup. Current production state and external HA handoff application are **pending reconciliation**. This documentation checkpoint used no production Home Assistant access. For a future approved rollout, use the [Phase 4D runbook](docs/PHASE4D.md). It calls for verified backups, recovery of the exact prior integration tree and config-entry options, configuration validation, and explicit restart approval. Preserve entity identity, recorder history and existing options. Production activation and physical equipment tests are separate approval gates.

## Next actions

1. Active development session owner: confirm branch and HEAD with `git status --short --branch` and `git rev-parse HEAD`. Record unpublished work, current candidate version, open defects and the approved milestone.
2. Check [Actions](https://github.com/JeffBasso/home-assistant-myuplink/actions) on the reconciled SHA. Record Python, frontend, hassfest, screenshot and HACS outcomes separately. Capture isolated HA acceptance status and any checks that remain pending.
3. Integrate the documentation commit in coordination with the branch owner. Refresh this handoff and the executive review with the confirmed status and first executable approved task. Use [DAILY_START.md](DAILY_START.md) and [DAILY_CLOSE.md](DAILY_CLOSE.md) for subsequent sessions.
