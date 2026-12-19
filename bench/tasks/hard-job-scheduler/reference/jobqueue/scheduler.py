from .model import CycleError, Job, RunResult, UnknownDependency


class Scheduler:
    def __init__(self, handler):
        if not callable(handler):
            raise TypeError("handler must be callable")
        self._handler = handler
        self._jobs = {}
        self._seq = {}

    def add(self, job):
        if not isinstance(job, Job):
            raise TypeError("job must be a Job")
        if not isinstance(job.id, str) or not job.id.strip():
            raise ValueError("job id must be a non-empty string")
        if isinstance(job.max_retries, bool) or not isinstance(job.max_retries, int) or job.max_retries < 0:
            raise ValueError("max_retries must be a non-negative int")
        if job.id in self._jobs:
            raise ValueError("duplicate job id: %s" % (job.id,))
        self._jobs[job.id] = job
        self._seq[job.id] = len(self._seq)

    def _validate(self):
        for job in self._jobs.values():
            for dep in job.deps:
                if dep not in self._jobs:
                    raise UnknownDependency("job %s depends on unknown job %s" % (job.id, dep))
        state = {}

        def visit(job_id, trail):
            mark = state.get(job_id, 0)
            if mark == 1:
                cycle = trail[trail.index(job_id):] + [job_id] if job_id in trail else trail + [job_id]
                raise CycleError("dependency cycle: %s" % " -> ".join(cycle))
            if mark == 2:
                return
            state[job_id] = 1
            for dep in self._jobs[job_id].deps:
                visit(dep, trail + [job_id])
            state[job_id] = 2

        for job_id in self._jobs:
            visit(job_id, [])

    def run(self):
        self._validate()
        pending = list(self._jobs.keys())
        result = RunResult()
        succeeded = set()
        failed = set()
        blocked = set()

        while pending:
            changed = True
            while changed:
                changed = False
                for job_id in list(pending):
                    job = self._jobs[job_id]
                    if any(dep in failed or dep in blocked for dep in job.deps):
                        pending.remove(job_id)
                        blocked.add(job_id)
                        result.blocked.append(job_id)
                        changed = True
            if not pending:
                break
            ready = [job_id for job_id in pending
                     if all(dep in succeeded for dep in self._jobs[job_id].deps)]
            job_id = min(ready, key=lambda jid: (-self._jobs[jid].priority, self._seq[jid]))
            job = self._jobs[job_id]
            for attempt in range(1, job.max_retries + 2):
                result.attempts[job_id] = result.attempts.get(job_id, 0) + 1
                result.order.append(job_id)
                try:
                    self._handler(job, attempt)
                    ok = True
                except Exception:
                    ok = False
                if ok:
                    succeeded.add(job_id)
                    result.succeeded.append(job_id)
                    pending.remove(job_id)
                    break
            else:
                failed.add(job_id)
                result.failed.append(job_id)
                pending.remove(job_id)
        return result
