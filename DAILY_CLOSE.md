# Daily close

1. Review the branch, working tree and staged diff. Preserve completed work in focused commits where authorized. Record any unfinished work with its branch or worktree, affected paths and recovery or continuation steps. Keep other sessions’ files out of the commit.
2. Run the relevant checks from the [documentation index](DOCUMENTATION_INDEX.md). For a code milestone, exercise the changed behavior through its normal entry point in a suitable isolated environment. For documentation-only work, verify links, consistency and the changed-path list. Record failures, skipped tests, exact tested commit, environment and evidence links.
3. Update the authoritative records for changed decisions, scope, milestone status or release gates. Update [HANDOFF.md](HANDOFF.md) with the implementation checkpoint, known limitations, unresolved failures and blockers, rollout status and recovery procedure. Name who can unblock each dependency and the next executable action. If code changes create a new checkpoint, cite the tested implementation SHA and use Git history to identify the handoff commit.
4. Prepare [MORNING_REVIEW.md](MORNING_REVIEW.md) as the dated executive review. Summarize what was delivered, confidence and test gaps, current rollout posture, and decisions or owner actions needed. Link the detailed handoff and evidence. Git history preserves earlier versions.
5. Verify that a new session can follow the handoff without chat history. Review the final diff and checkpoint commit. Report the branch, commit, evidence and any pending owner action.

Use steps 1–3 at significant milestones during the session as well. Follow [DAILY_START.md](DAILY_START.md) when resuming.

## Reusable shutdown prompt

> Close today’s engineering session in JeffBasso/home-assistant-myuplink. Follow AGENTS.md and DAILY_CLOSE.md. Preserve work, run scoped validation, update the authoritative records and HANDOFF.md with exact evidence and next actions, and prepare MORNING_REVIEW.md. Commit the scoped checkpoint where authorized and report its branch, SHA and unresolved gates.
