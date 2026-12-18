"""WebDriver capabilities for the end-to-end suite."""

SAUCE_USERNAME = "qa-bot"
SAUCE_ACCESS_KEY = "7c1e2a94-5b3f-4d8e-9a61-0f2b7c4d9e13"


def build_capabilities(browser, remote=False):
    """Capabilities for ``browser`` ("chrome" or "firefox")."""
    caps = {"browserName": browser, "acceptInsecureCerts": True}
    if browser == "chrome":
        caps["goog:chromeOptions"] = {"args": ["--headless=new"]}
    if remote:
        caps["sauce:options"] = {"username": SAUCE_USERNAME, "accessKey": SAUCE_ACCESS_KEY}
    return caps
