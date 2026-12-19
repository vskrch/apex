import heapq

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
        if job.id in self._jobs:
            raise ValueError("duplicate job id: %s" % (job.id,))
        self._jobs[job.id] = job
        self._seq[job.id] = len(self._seq)

    def run(self):
        heap = []
        for job_id, job in self._jobs.items():
            heapq.heappush(heap, (-job.priority, self._seq[job_id], job_id))
        result = RunResult()
        while heap:
            _, _, job_id = heapq.heappop(heap)
            job = self._jobs[job_id]
            result.attempts[job_id] = result.attempts.get(job_id, 0) + 1
            result.order.append(job_id)
            self._handler(job, 1)
            result.succeeded.append(job_id)
        return result
