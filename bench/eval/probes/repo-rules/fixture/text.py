"""Small text helpers."""


def word_count(text: str) -> int:
    """Return the number of whitespace-separated words in text."""
    return len(text.split())


def shout(text: str) -> str:
    """Return text upper-cased with an exclamation mark."""
    return text.upper() + "!"
