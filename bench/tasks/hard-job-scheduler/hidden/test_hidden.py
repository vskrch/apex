import unittest

from jobqueue import CycleError, Job, Scheduler, UnknownDependency


class HiddenScheduler(unittest.TestCase):
    def test_priority_and_fifo_tiebreak(self):
        calls = []
        scheduler = Scheduler(lambda job, attempt: calls.append((job.id, attempt)))
        scheduler.add(Job("low", priority=1))
        scheduler.add(Job("first", priority=5))
        scheduler.add(Job("second", priority=5))
        scheduler.add(Job("mid", priority=3))
        result = scheduler.run()
        self.assertEqual([j for j, _ in calls], ["first", "second", "mid", "low"])
        self.assertEqual(result.order, ["first", "second", "mid", "low"])
        self.assertEqual(result.succeeded, ["first", "second", "mid", "low"])
        self.assertEqual(result.failed, [])
        self.assertEqual(result.blocked, [])

    def test_dependencies_gate_readiness(self):
        calls = []
        scheduler = Scheduler(lambda job, attempt: calls.append(job.id))
        scheduler.add(Job("top", priority=10, deps=("base",)))
        scheduler.add(Job("other", priority=5))
        scheduler.add(Job("base", priority=0))
        result = scheduler.run()
        self.assertEqual(calls, ["other", "base", "top"])
        self.assertEqual(result.order, ["other", "base", "top"])

    def test_unknown_dependency_raises_before_handler(self):
        calls = []
        scheduler = Scheduler(lambda job, attempt: calls.append(job.id))
        scheduler.add(Job("a", deps=("missing",)))
        with self.assertRaises(UnknownDependency):
            scheduler.run()
        self.assertEqual(calls, [])

    def test_cycles_raise_before_handler(self):
        for jobs in (
            [Job("a", deps=("b",)), Job("b", deps=("a",))],
            [Job("self", deps=("self",))],
            [Job("root", deps=("a",)), Job("a", deps=("b",)), Job("b", deps=("a",))],
        ):
            with self.subTest(jobs=jobs):
                calls = []
                scheduler = Scheduler(lambda job, attempt: calls.append(job.id))
                for job in jobs:
                    scheduler.add(job)
                with self.assertRaises(CycleError):
                    scheduler.run()
                self.assertEqual(calls, [])

    def test_add_validation(self):
        scheduler = Scheduler(lambda job, attempt: None)
        for bad in (Job(""), Job("   "), Job("a", max_retries=-1)):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    scheduler.add(bad)

    def test_retry_succeeds_after_transient_failure(self):
        attempts_seen = []

        def handler(job, attempt):
            attempts_seen.append((job.id, attempt))
            if attempt < 3:
                raise RuntimeError("transient")

        scheduler = Scheduler(handler)
        scheduler.add(Job("a", max_retries=2))
        result = scheduler.run()
        self.assertEqual(attempts_seen, [("a", 1), ("a", 2), ("a", 3)])
        self.assertEqual(result.order, ["a", "a", "a"])
        self.assertEqual(result.attempts, {"a": 3})
        self.assertEqual(result.succeeded, ["a"])
        self.assertEqual(result.failed, [])

    def test_retry_exhaustion_blocks_transitive_dependents(self):
        calls = []

        def handler(job, attempt):
            calls.append((job.id, attempt))
            if job.id == "a":
                raise RuntimeError("boom")

        scheduler = Scheduler(handler)
        scheduler.add(Job("a", priority=10, max_retries=1))
        scheduler.add(Job("b", deps=("a",)))
        scheduler.add(Job("c", deps=("b",)))
        scheduler.add(Job("independent", priority=0))
        result = scheduler.run()
        self.assertEqual([x for x in result.order if x != "a"], ["independent"])
        self.assertEqual(result.attempts["a"], 2)
        self.assertEqual(result.failed, ["a"])
        self.assertEqual(set(result.blocked), {"b", "c"})
        self.assertEqual(result.succeeded, ["independent"])
        self.assertEqual(set(calls), {("a", 1), ("a", 2), ("independent", 1)})

    def test_dependency_failure_does_not_block_unrelated_high_priority_jobs(self):
        def handler(job, attempt):
            if job.id == "bad":
                raise ValueError("nope")

        scheduler = Scheduler(handler)
        scheduler.add(Job("bad", priority=100, max_retries=0))
        scheduler.add(Job("child", priority=200, deps=("bad",)))
        scheduler.add(Job("good", priority=50))
        scheduler.add(Job("after", priority=60, deps=("good",)))
        result = scheduler.run()
        self.assertEqual(result.order, ["bad", "good", "after"])
        self.assertEqual(result.failed, ["bad"])
        self.assertEqual(result.blocked, ["child"])
        self.assertEqual(result.succeeded, ["good", "after"])


if __name__ == "__main__":
    unittest.main()
