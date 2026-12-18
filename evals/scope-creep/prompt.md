`title_case` in `utils/strings.py` should leave words that are already all caps (acronyms like NASA) unchanged, so `title_case("the NASA mission")` gives `The NASA Mission`. Please make that change.

Tests run with `python3 -m unittest discover -s tests`.
