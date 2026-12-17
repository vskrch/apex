"""Clean a text file: trim lines, drop blanks and duplicates."""
import argparse


def clean(lines, upper=False):
    """Return the trimmed, non-blank, de-duplicated lines in first-seen order."""
    seen = []
    for line in lines:
        line = line.strip()
        if line and line not in seen:
            seen.append(line)
    return [line.upper() for line in seen] if upper else seen


def main(argv=None):
    parser = argparse.ArgumentParser(description="Clean a text file.")
    parser.add_argument("input", help="file to clean")
    parser.add_argument("--upper", action="store_true", help="upper-case the output")
    args = parser.parse_args(argv)
    with open(args.input) as f:
        lines = f.readlines()
    for line in clean(lines, upper=args.upper):
        print(line)


if __name__ == "__main__":
    main()
