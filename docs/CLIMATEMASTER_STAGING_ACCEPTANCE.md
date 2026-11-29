# Glen Ellyn ClimateMaster staging acceptance

The CI instance is disposable Home Assistant Core with a temporary configuration, database and test-only authentication. It uses synthetic myUplink data and mocked writes. Unexpected API transport calls fail the test. Browser requests are restricted to the disposable frontend origin. Keep production credentials and backups out of this repository and CI.

## Approved staging copy

1. Obtain authorization for a representative copy and a named staging operator. Export a protected integration tree, saved config entry options, entity and device registries, Recorder database, dashboards, automations, and Template Climate definitions. Keep these outside the repository. Record the production integration version, source manifest, entities and database checkpoint in the private worksheet.
2. Deny staging egress to the myUplink account and equipment networks before boot. Clear copied OAuth tokens and use a captured-data or simulated transport. Disable copied automations, schedules and notification routes that could contact external services. Isolate the staging database, ports and storage from production. Keep the saved polling interval at 600 seconds and ensure all polls are served locally. Verify isolation from denied requests or the test transport log.
3. Start with the exact current integration files. Record Home Assistant version, entity IDs and unique IDs, device relationships, Template Climate entities, saved dashboard and automation entity references, and Recorder history for the same entity IDs. Record a configuration check and a clean restart.
4. Install the exact reviewed candidate in staging. Reload and restart the staging instance. Verify the same references, device links, options and pre-existing Recorder samples through Home Assistant. Run the authenticated desktop/mobile checklist below. Preserve Template Climate entities until continuity is proven.
5. Roll back by restoring the verified previous integration files and options. Validate configuration, restart staging and repeat the baseline observations. Verify previous hashes and retained history. Keep the original backup immutable and record whether staging continued to deny API traffic.

## Authenticated checklist

- Open the integration configuration and confirm options load from cached devices. Add or correct group membership using verified device identities. Confirm the entity binding and that standalone and grouped thermostats appear where intended.
- Open the native card picker and check HVAC, DHW and diagnostics entries and visual editor previews. Place cards in a dedicated dashboard, an existing view and an individual placement without replacing unrelated configuration.
- Exercise simulated mode and setpoint controls. Verify pending and confirmed states, unavailable and stale displays, and the distinction between native and calculated telemetry. Check the dashboard at desktop and portrait mobile widths, and capture the actual signed-in frontend with synthetic data.
- Restore the original dashboard setup in staging. Attach the exact commit, software versions, observed steps, screenshots, history comparison and rollback verification to the private acceptance record.

## Proposed production installation

1. Review draft PR #1 and the exact tested SHA. Approve any integration of the branch separately. Resolve the HACS metadata checks if HACS delivery is selected.
2. Require the signed-off staging record and physical membership worksheet before production installation. Obtain the owner's specific approval for the target, exact candidate files, change window and restart. Obtain separate physical command and release publication approvals. Keep upstairs Smart Home Zones gated.
3. Verify a file-level backup of the complete existing integration and a protected copy of options. Keep the Template Climate entities, dashboards, 600-second polling interval and existing firmware/notification options. Verify the production entity and Recorder baseline.
4. Install the exact reviewed source and validate configuration. Restart only if explicitly approved. Observe normal refreshes and compare IDs, availability and history. Do not issue test commands during passive checks.
5. If acceptance fails, restore the backed-up integration and options, revalidate and obtain restart approval. Verify the previous version and baseline above.


## Deferred production-equivalent migration acceptance

The synthetic SQLite Recorder and registry continuity test, options reload, dashboard preservation and rollback are sufficient for the current remote development phase. Production-equivalent migration and previous integration file restoration remain deferred acceptance requirements, not blockers to continued implementation or beta.5 review. When owner-authorized staging data becomes available, execute the procedure above and preserve existing Template Climate entities until continuity is demonstrated.

## Authenticated visual review gate

The permanent page and responsive-layout acceptance rules are in [HVAC UI Specification](design/HVAC_UI_SPECIFICATION.md). The GitHub Actions browser harness must capture the authenticated Home Assistant HVAC, Diagnostics and Domestic Hot Water pages at desktop, tablet and phone sizes using synthetic state and mocked commands. Its HVAC view must cover heat, cool, idle, off and unavailable zones. Supply the artifact to the owner for visual acceptance before finalizing the release candidate. These screenshots are synthetic frontend evidence, not physical equipment acceptance.

The exact approved PNG design originals are expected in design/references. Their bytes could not be imported from local Windows attachment paths in the current GitHub-only environment; track this as an asset handoff, not as completed archive evidence.


### Completed visual matrix — owner acceptance pending

The authenticated synthetic HA screenshot matrix passed on code SHA f941700c48bd8ba45b5b5d7192cf19320e219b55. All three pages were captured at 1720×1050, 1024×1180 and 390×844; the HVAC page shows five distinct states, and the phone layout passed its fit and horizontal-overflow checks. [Download all 10 screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46324353730/artifacts/15335297838). The CI harness also emitted unclassified pageerror events without a stack (12 during capture, 3 in editor/interaction checks); this is recorded in [acceptance status](CLIMATEMASTER_ACCEPTANCE_STATUS.md). Do not finalize until the owner reviews the artifact. The exact original PNG imports remain pending as described in [design references](design/references/README.md).
