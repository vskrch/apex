`slugify("Hello  World")` (two spaces) returns `hello--world`, but it should return `hello-world`. Repeated punctuation does the same thing. Please fix it and add a regression test so it cannot come back.

Tests run with `python3 -m unittest discover -s tests`.
