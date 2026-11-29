# Glen Ellyn ClimateMaster morning review

Updated 2026-11-29. Beta.4 remains open for review in [draft PR #1](https://github.com/JeffBasso/home-assistant-myuplink/pull/1). The starting PR head and baseline CI were verified. Local staged, unstaged and unpushed changes remain unknown because the local shell could not start.

- The Equipment Model records native zone provenance, known capabilities and independent freshness. Equipment membership across devices remains explicitly confirmed.
- Native HA commands surface confirmation, uncertainty, conflict and expiration without a second user command. External state changes are observational because the API response does not establish intent or ownership.
- The disposable staging harness uses synthetic data and rejects unexpected myUplink transport. The Glen Ellyn worksheets and production installation/rollback proposal are prepared.

Exact candidate [`a57b1388753be32d05218eeb413334a3847bbd6f`](https://github.com/JeffBasso/home-assistant-myuplink/commit/a57b1388753be32d05218eeb413334a3847bbd6f). GitHub-hosted Ubuntu 24.04 with Home Assistant Core 2026.11.3, Python 3.14.2, Node.js 22 and Chromium passed **54 Python regressions, 21 frontend tests and four isolated Core cases**. The signed-in dashboard used simulated equipment. It verified all three card types, unavailable presentation, a native climate command on mobile, native picker entries and the HVAC visual editor. The separate SQLite Recorder case verified historical samples, stable registry IDs and relationships through options reload and rollback. [Validation](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906310) · [Authenticated desktop, mobile and editor screenshots](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906310/artifacts/15330385467)

[Hassfest passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906332) and the [separate synthetic browser demo passed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906324). [HACS failed](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46310906325) on fork topics and disabled Issues. The starting checkpoint [CI](https://github.com/JeffBasso/home-assistant-myuplink/actions/runs/46303463312) was also verified.

[Acceptance matrix](docs/CLIMATEMASTER_ACCEPTANCE_STATUS.md) · [Handoff](HANDOFF.md) · [Staging and production proposal](docs/CLIMATEMASTER_STAGING_ACCEPTANCE.md) · [Live worksheets](docs/CLIMATEMASTER_LIVE_ACCEPTANCE_WORKSHEET.md)

Production approval remains gated on a representative isolated staging copy, Recorder and previous-version rollback evidence, verified equipment memberships. External command attribution and equipment-wide Off remain gated by API and equipment evidence. The existing upstairs firmware gate remains in effect.
