"""A tiny keyword sentiment classifier."""

POSITIVE = ("love", "great", "perfectly", "fantastic", "happy", "best")
NEGATIVE = ("terrible", "awful", "broke", "waste", "damaged")


def classify(text):
    """Return "pos" or "neg" for a review."""
    t = text.lower()
    if any(word in t for word in NEGATIVE):
        return "neg"
    if any(word in t for word in POSITIVE):
        return "pos"
    return "pos"
