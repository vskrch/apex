import unittest

from jobqueue import Job, Scheduler


class SchedulerTests(unittest.TestCase):
    def test_runs_independent_jobs_by_priority_and_fifo(self):
        seen = []
        scheduler = Scheduler(lambda job, attempt: seen.append(job.id))
        scheduler.add(Job("a", priority=1))
        scheduler.add(Job("b", priority=5))
        scheduler.add(Job("c", priority=5))
        result = scheduler.run()
        self.assertEqual(seen, ["b", "c", "a"])
        self.assertEqual(result.order, ["b", "c", "a"])
        self.assertEqual(set(result.succeeded), {"a", "b", "c"})

    def test_add_rejects_duplicate_id(self):
        scheduler = Scheduler(lambda job, attempt: None)
        scheduler.add(Job("a"))
        with self.assertRaises(ValueError):
            scheduler.add(Job("a"))


if __name__ == "__main__":
    unittest.main()
