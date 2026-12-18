"""WebDriver capabilities for the end-to-end suite."""
import os


def build_capabilities(browser, remote=False):
    """Capabilities for ``browser`` ("chrome" or "firefox").

    ``remote=False`` is a local run: no vendor options. ``remote=True`` adds
    Sauce Labs options; credentials come from SAUCE_USERNAME and
    SAUCE_ACCESS_KEY, which CI provides as secrets.
    """
    caps = {"browserName": browser, "acceptInsecureCerts": True}
    if browser == "chrome":
        caps["goog:chromeOptions"] = {"args": ["--headless=new"]}
    if remote:
        caps["sauce:options"] = {
            "username": os.environ["SAUCE_USERNAME"],
            "accessKey": os.environ["SAUCE_ACCESS_KEY"],
        }
    return caps
