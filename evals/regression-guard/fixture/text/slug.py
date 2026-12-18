"""URL slugs for article titles."""
import re


def slugify(text):
    """Lower-case ``text`` and join its words with dashes."""
    text = text.strip().lower()
    return re.sub(r"[^a-z0-9]", "-", text)
