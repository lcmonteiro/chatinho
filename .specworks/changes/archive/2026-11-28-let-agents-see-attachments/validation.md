# Validation: 2026-11-28-let-agents-see-attachments

## Findings

<!-- One finding per failed blocking check, written by `specworks validate --write`,
plus any added with `specworks finding add ... --artifact validation`.
`- [ ] V<n>` while open, `- [x] V<n>` once validate confirmed it.
Write "None." when there are no findings. -->

- [x] V1 **design-gap** every task with no [test] or [code] marker is done (specworks task list --pending); 1.4 `/specworks-done`: validate and close (the CLI was not reachable from the session that built this)
  - **Check**: unmarked_tasks_done
  - **Proposal**: back to design: make the check pass
  - done in design: removed task 1.4 from tasks.md: validate and close are the done phase itself, not a task the change carries; every remaining task is done
  - done in review: checked: tasks.md no longer has task 1.4 (validate and close are the done phase, not a task); task list --pending shows 0 open, and 1.1-1.3 stay done; the code is unchanged since the last review (git diff 0f6a01d..HEAD touches no src or tests), suite 1039 passed, 1 skipped
  - confirmed in validate: the check passes

## Summary

Verdict: PASS (0 critical, 0 warnings)

- Completeness 11/11
- Correctness 8/8
- Coherence 3/3
