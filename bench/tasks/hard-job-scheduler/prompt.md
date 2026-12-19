The job scheduler currently runs independent jobs by priority, but it ignores dependencies, retries, and graph validation. Finish the scheduler in `jobqueue/` so it meets this specification.

API:
- `Job(id, priority=0, deps=(), max_retries=0)` is a frozen dataclass in `jobqueue.model`.
- `Scheduler(handler)` is in `jobqueue.scheduler`. `handler` is called as `handler(job, attempt)` where `attempt` starts at 1. Returning normally means the attempt succeeded; raising an `Exception` means it failed.
- `Scheduler.add(job)` rejects a duplicate id, an empty/whitespace-only id, and a negative or non-int `max_retries` with `ValueError`.
- `Scheduler.run()` returns a `RunResult` from `jobqueue.model`.

Scheduling rules:
- Before calling the handler, validate the graph: a dependency on an unknown job id raises `UnknownDependency`; a dependency cycle (including a self-dependency) raises `CycleError`. Both classes live in `jobqueue.model`. No handler calls happen when validation fails.
- A job becomes ready only after all of its dependencies have succeeded. Among ready jobs, choose the highest `priority` (higher number first); break ties by insertion order into the scheduler (earlier first).
- Append every handler attempt's job id to `result.order` and count it in `result.attempts`.
- If an attempt raises and the job still has retries left, retry that same job immediately before choosing another ready job. Attempts allowed are `max_retries + 1`.
- If a job exhausts its retries, record it in `result.failed` and never attempt jobs that transitively depend on it; record those dependents in `result.blocked` instead. Independent work continues.
- Record each job that succeeds in `result.succeeded`. A job appears in exactly one of `succeeded`, `failed`, or `blocked` when `run()` finishes.
- `result.order` is the attempt sequence; the final status lists may be in the order they were finalized.
