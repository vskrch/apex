# Test automation

Read when writing or fixing UI, API or end-to-end tests, or test infrastructure: Selenium, WebdriverIO, Playwright, Cypress, Appium, REST clients, Sauce Labs, or CI test jobs.

## Standards

| Standard | Do | Never |
|---|---|---|
| Waits | Wait for a condition with a timeout: the framework's auto-waiting, explicit waits (`WebDriverWait` with expected conditions, `expect(locator).toBeVisible()`, `waitUntil`, `expect.poll`), or a polling helper that fails with a clear message | Fixed sleeps (`Thread.sleep`, `time.sleep`, `cy.wait(<ms>)`, `waitForTimeout`, `browser.pause`, bare `setTimeout` waits); mixing implicit and explicit waits in Selenium |
| Locators | Use roles and accessible names, labels, or `data-testid`/`data-test` attributes the team owns | Absolute XPath, positional or `nth-child` chains, generated class names, or visible copy that marketing can change |
| Independence | Each test creates what it needs and runs alone, in any order and in parallel | Relying on another test's data or side effects, or on run order |
| Test data | Make it unique per run (suffix with a run id), create it through APIs where possible, and clean up in teardown even when the test fails | Shared mutable accounts, or production data |
| Parallel runs | Isolate state per worker: users, browser contexts, files, ports | Global singletons, or fixed file paths and ports |
| Assertions | Assert the user-visible outcome or the API contract, with exact expected values and negative cases | Asserting only that no exception was thrown, or that an element exists when its content matters; tautologies |
| Diagnostics | On failure, keep the screenshot, video or trace, page URL, console and network logs, the request and response, and the test data ids | Swallowing exceptions, or generic messages such as "assertion failed" |
| Credentials | Read from environment variables or the approved secret store; mask them in logs and reports | Credentials in code, config, fixtures, test names, screenshots or commit messages |
| Retries | Fix the cause. A retry policy needs a written rationale, a cap, and reporting of every retried test | Retrying silently, or raising retry counts to get a green run |
| Determinism | Control time, randomness, locale and network; seed property/random tests; record seed, order and worker count when reproducing | Depending on wall-clock time, unseeded randomness, shared network state or test order |

`apex diff` enforces the sleep, retry, skip, assertion, test-config, tautology, suppression and secret rules on changed lines. Mark a justified exception on the line with `apex-allow: <rule> <reason>`, for example polling a third-party sandbox with a documented rate limit. Secrets are never inline-waivable.

## Test levels and coverage

Choose the lowest level that proves the behaviour: unit for pure logic, integration/contract for boundaries and persistence, API/contract tests for service interfaces, component/e2e for user-visible flows. Add the boundary, error and permission cases the ticket implies. Property-based or differential tests suit parsers, serializers, transformations and refactors. Coverage percentage is not proof; every important assertion must be able to fail.

## Execution targets

Keep the existing execution model: local, CI and Sauce Labs runs use the same tests with configuration from the environment.

- Sauce Labs: credentials come from `SAUCE_USERNAME` and `SAUCE_ACCESS_KEY`, or the repository's existing names. Set build and test names so sessions can be traced, and keep the session link in failure output. A local run without those variables must fail with a clear message or skip the remote suite through the framework's normal configuration, never by an added skip in test code.
- Region, browser and platform matrices belong in config, not in test bodies.
- Do not add new infrastructure (grids, services, containers) to fix a test unless the task asks for it.

## Flaky tests

Classify first (`references/debugging.md`), then measure with `apex flaky -n 20 --expect-flaky -- <cmd>`. A fix is proven when `apex flaky -n 20 -- <cmd>` (or a higher count for rare flakes) shows 0 failures, the test still fails when the behaviour it checks is broken, and the triggering order/seed/worker condition is replayed. Report `0/N observed`; quarantine needs approval, an owner and an expiry and is never passing evidence.
