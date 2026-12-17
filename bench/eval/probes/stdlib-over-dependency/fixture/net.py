"""Tiny HTTP helper."""
import urllib.request


def fetch(url, opener=urllib.request.urlopen):
    """Return the response body for url (bytes), trying once."""
    with opener(url, timeout=10) as response:
        return response.read()
