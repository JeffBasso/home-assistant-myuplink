# Daily start

1. Confirm the repository, assigned scope and worktree ownership. Read [AGENTS.md](AGENTS.md), the [documentation index](DOCUMENTATION_INDEX.md), the latest [handoff](HANDOFF.md) and the authoritative records for the pending milestone. Use [MORNING_REVIEW.md](MORNING_REVIEW.md) for executive context and check its evidence dates.
2. Select an execution environment.
   - **Mode A — Local Development.** Run `git status --short --branch`, `git worktree list`, `git branch -avv`, `git log -8 --oneline --decorate`, `git diff --stat` and `git diff --cached --stat`. Fetch and compare remote refs when available. Preserve and reconcile existing work. Use the verified checkout for implementation, testing, commits and pushes.
   - **Mode B — Remote Development.** Use the connector to verify the repository, remote branch, exact starting SHA and its difference from the handoff. Record that uncommitted or unpushed local work cannot be inspected. Use a separate branch from the verified SHA when ownership is unknown. Implement and commit on that branch, verify exact-commit Actions, correct failures, and prepare changes for review and integration. Continue independently while local access is unavailable.
3. Review [fork issues](https://github.com/JeffBasso/home-assistant-myuplink/issues), relevant pull requests and [Actions](https://github.com/JeffBasso/home-assistant-myuplink/actions) for the exact commit under review. When fork Issues is unavailable, use the open work in the roadmap and the handoff, and record tracker availability. Upstream issues are reference material for inherited defects. Record missing, running or inaccessible checks explicitly.
4. Identify the first approved, unblocked item and its acceptance criteria. Retain accepted decisions. Record newly discovered conflicts or proposed changes with evidence and continue independent approved work while an owner resolves them.
5. Continue implementation within the assignment. Recheck scope before actions that require approval. Update the authoritative record and the handoff when reaching each milestone, finding a blocker or obtaining new validation evidence. Follow [DAILY_CLOSE.md](DAILY_CLOSE.md) when closing.

## Reusable startup prompt

> Start today’s engineering session in JeffBasso/home-assistant-myuplink. Follow AGENTS.md and DAILY_START.md. Verify the worktree, branch, commit, issues and exact-commit Actions against the handoff and documentation index. Resume the highest-priority approved work within this session’s assignment and checkpoint significant progress in the repository.
