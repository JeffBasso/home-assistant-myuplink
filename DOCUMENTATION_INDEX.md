# Documentation index

Start with [AGENTS.md](AGENTS.md), [daily startup](DAILY_START.md) and the [latest handoff](HANDOFF.md). Use [daily close](DAILY_CLOSE.md) for the checkpoint and reporting procedure.

| Category | Authoritative location and usage |
| --- | --- |
| Project requirements, scope and acceptance | [ClimateMaster roadmap](docs/CLIMATEMASTER_ROADMAP.md), especially Scope and operating boundaries and Acceptance and release gates. Update approved requirement changes there. |
| Staging acceptance and owner review | [Acceptance playbook](docs/CLIMATEMASTER_STAGING_ACCEPTANCE.md), [status matrix](docs/CLIMATEMASTER_ACCEPTANCE_STATUS.md) and [live worksheets](docs/CLIMATEMASTER_LIVE_ACCEPTANCE_WORKSHEET.md). |
| Architecture and decisions | [Beta.4 architecture closure](docs/CLIMATEMASTER_ARCHITECTURE_CLOSURE.md) records capability and command evidence.  [Phase 4D](docs/PHASE4D.md) for architecture, terminology, component boundaries and migration rationale. Observe its proposed and unresolved labels. [Phase 4C](docs/PHASE4C.md) preserves backend decisions and exact candidate evidence. The roadmap records approved scope and gates. |
| Application setup and supported behavior | [ClimateMaster application guide](docs/CLIMATEMASTER_APPLICATION.md). Use the manifest, source and tests at the exact Git commit to verify what is implemented. A source observation that conflicts with an approved decision requires reconciliation. |
| Development plan and backlog | [ClimateMaster roadmap](docs/CLIMATEMASTER_ROADMAP.md) for sequencing and phase gates. [Fork issues](https://github.com/JeffBasso/home-assistant-myuplink/issues) track issues when available. Use the roadmap and handoff while Issues is disabled. [Upstream issues](https://github.com/jaroschek/home-assistant-myuplink/issues) provide inherited integration context. |
| Current status and next session | [HANDOFF.md](HANDOFF.md) is the current resumable record. [MORNING_REVIEW.md](MORNING_REVIEW.md) is a dated executive snapshot and may lag the handoff. Git history preserves earlier checkpoints. |
| Test definitions and results | [Phase 4 validation](.github/workflows/phase4-validation.yaml), [hassfest](.github/workflows/hassfest.yaml), [HACS](.github/workflows/hacs.yaml), and the [synthetic browser demo](.github/workflows/climatemaster-demo.yaml). Phase 4 validation also produces authenticated staging evidence. [Actions](https://github.com/JeffBasso/home-assistant-myuplink/actions) and handoff evidence record exact-commit outcomes. |
| Deployment and rollback | [Phase 4D](docs/PHASE4D.md) for migration, backup and recovery gates, and [1.8.6-beta.4 draft release notes](docs/releases/1.8.6-beta.4.md) for the current development candidate. |
| Upstream installation and licensing | [README.md](README.md) and [LICENSE](LICENSE). |
| Historical HA handoff reconciliation | [Phase 4C patch](docs/patches/climatemaster_handoff_phase4c.patch), [Phase 4D patch](docs/patches/climatemaster_handoff_phase4d.patch) and [application checkpoint patch](docs/patches/climatemaster_handoff_application_checkpoint.patch). These are dated, sanitized proposals for an external HA file. Their presence does not establish application or current HA state. |

Keep new decisions in the relevant source above and put the date, rationale, approval and evidence there. Link those entries from checkpoints. If existing records disagree, capture both references and the evidence in the handoff for the owner to reconcile.
