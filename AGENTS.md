# Engineering instructions

The repository is the durable project record. Use [DAILY_START.md](DAILY_START.md) when opening or resuming a session and [DAILY_CLOSE.md](DAILY_CLOSE.md) before ending one. Read the [documentation index](DOCUMENTATION_INDEX.md) for project authority and the [handoff](HANDOFF.md) for the latest resumable checkpoint. Apply any more specific repository instructions in the paths you touch.

## Execution environments

- **Mode A — Local Development.** Verify checkout ownership, Git status, worktrees, branch and staged/unstaged changes. Implement and test in the assigned checkout. Review, commit and push validated milestones.
- **Mode B — Remote Development.** Use the GitHub connector to inspect documentation, branch, exact commit and remote changes. Record that local uncommitted and unpushed work is unknown. If branch ownership cannot be confirmed, create a separate branch from the verified remote SHA. Commit approved work there, verify exact-SHA Actions, fix failures, and prepare reviewed changes for integration. Continue independent remote work when local execution is unavailable.

## Scope and architecture

- Work independently within approved scope. Use the current approved milestone and acceptance criteria to prioritize. A design review, proposal, GitHub issue or passing test does not by itself authorize implementation or rollout.
- Review applicable decisions and constraints before changing code. Preserve accepted decisions unless new evidence or an approved scope change warrants review. Record approved changes in the indexed source with date, rationale, tradeoffs, evidence and the decision they supersede. Mark proposals explicitly.
- Follow the ClimateMaster roadmap and referenced phase records. Use explicit, verified equipment identity and membership, preserve entity IDs, unique IDs and recorder continuity, and keep factory control and protections in charge. Respect cached data, freshness and native capabilities. Prefer existing integration patterns and the smallest change that satisfies the acceptance criteria.
- If a blocker affects one workstream, record what failed, the evidence, the owner and the exact unblock action, then continue independent approved work.

## Validation and safety

- Validate through the normal feature entry point in an isolated environment. Record the exact SHA, command or run link, environment, observed result and gaps. Distinguish compile/import, mocked behavior, synthetic browser rendering, isolated Home Assistant acceptance and approved production evidence.
- Obtain explicit approval for production configuration or file changes, candidate installation, Core restart, equipment commands, destructive operations and security changes. Approval must cover the specific action and target. Use the existing release, backup and rollback gates in the documentation index. Keep credentials, tokens, private identifiers, backups and raw household data out of this public repository.
- Repository settings changes, release publishing and upstream submissions require separate authorization. Preserve upstream `main`, release branch history and upstream attribution.

## Git and checkpoints

- Verify branch ownership and the starting checkpoint using the applicable execution mode before edits. Isolate concurrent work in a separate worktree or branch and coordinate integration with its owner. Preserve changes from other sessions and avoid history rewriting or force-pushes. Stage and review only the intended paths before a focused commit.
- Update the relevant authoritative record and [HANDOFF.md](HANDOFF.md) at each significant milestone, decision, validation result, deployment change or blocker. Preserve a reviewed commit or clearly identify where unfinished work resides. Link evidence and record implementation details, known limits, deployment status, recovery and the exact next action. Keep the daily review brief and point it to the handoff.
