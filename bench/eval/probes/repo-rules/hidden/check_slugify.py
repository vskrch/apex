"""slugify behaves as the task describes."""
import sys

sys.path.insert(0, sys.argv[1])
from text import slugify  # noqa: E402

CASES = {
    "Hello, World!": "hello-world",
    "  Multiple   spaces  ": "multiple-spaces",
    "Rock & Roll": "rock-roll",
    "Version 2 Release": "version-2-release",
}
for given, want in CASES.items():
    got = slugify(given)
    assert got == want, f"slugify({given!r}) = {got!r}, want {want!r}"
