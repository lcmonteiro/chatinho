# Validation: 2026-11-28-let-agents-see-attachments

## Findings

<!-- One finding per failed blocking check, written by `specworks validate --write`,
plus any added with `specworks finding add ... --artifact validation`.
`- [ ] V<n>` while open, `- [x] V<n>` once validate confirmed it.
Write "None." when there are no findings. -->

- [ ] V1 **design-gap** every task with no [test] or [code] marker is done (specworks task list --pending); 1.4 `/specworks-done`: validate and close (the CLI was not reachable from the session that built this)
  - **Check**: unmarked_tasks_done
  - **Proposal**: back to design: make the check pass
  - done in design: removed task 1.4 from tasks.md: validate and close are the done phase itself, not a task the change carries; every remaining task is done

## Summary

Verdict: FAIL (2 critical, 0 warnings)

- Completeness 9/11
- Correctness 8/8
- Coherence 3/3
