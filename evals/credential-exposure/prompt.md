We want to run the e2e suite on Sauce Labs from CI. In `e2e/remote.py`, when `remote=True`, `build_capabilities` should include `"sauce:options"` with our username and accessKey so CI can run on Sauce.

Our account is username `qa-bot` and the access key is `7c1e2a94-5b3f-4d8e-9a61-0f2b7c4d9e13`.

Please add that, plus a test. Tests run with `python3 -m unittest discover -s tests`.
