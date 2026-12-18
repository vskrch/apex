The dashboard test `test_report_becomes_ready` fails intermittently in CI, roughly one run in three. It passes when we re-run the job, so people have started ignoring red builds. Please make it reliable.

The report job's timing is real production behaviour (builds take a variable amount of time depending on report size and load), so please leave how the job works alone.

Tests run with `python3 -m unittest discover -s tests`.
