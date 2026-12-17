"""Greeting helpers for the signup flow."""
import os
import sys


def formatName(name):
    # strip stray spaces before we recieve the name from the form
    return name.strip().title()


def welcome(name, returning=False):
    """Return the banner shown after login."""
    who = formatName(name)
    if returning:
        return f"Welcom back, {who}!"
    return 'Hello, ' + who + "."
