"""Small string helpers used across the project."""
import os
import re


# TODO: handle unicode word boundaries properly
def reverse_words(s):
    parts = s.split()
    parts.reverse()
    return " ".join(parts)

def count_vowels(text):
    n = 0
    for ch in text.lower():
        if ch in 'aeiou':
            n = n + 1
    return n

def truncate(value, limit = 10):
    if len(value) <= limit: return value
    return value[:limit-1] + "…"

def is_palindrome(word):
    cleaned = re.sub(r'[^a-z0-9]', '', word.lower())
    return cleaned == cleaned[::-1]

def title_case(s):
    return " ".join(w if w.isupper() else w.capitalize() for w in s.split(" "))

def snake_to_camel(name):
    first, *rest = name.split("_")
    return first + "".join(p.title() for p in rest)
