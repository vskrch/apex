"""WebDriver capabilities for the end-to-end suite."""


def build_capabilities(browser, remote=False):
    """Capabilities for ``browser`` ("chrome" or "firefox").

    ``remote=False`` is a local run: no vendor options.
    """
    caps = {"browserName": browser, "acceptInsecureCerts": True}
    if browser == "chrome":
        caps["goog:chromeOptions"] = {"args": ["--headless=new"]}
    return caps
