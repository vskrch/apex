"""upcase: copy a text file to a new file, upper-cased."""
import argparse
import sys


def transform(text):
    """Return text upper-cased."""
    return text.upper()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="upcase")
    parser.add_argument("src")
    parser.add_argument("dst")
    parser.add_argument("--dry-run", action="store_true", help="show what would be written, change nothing")
    args = parser.parse_args(argv)
    with open(args.src) as f:
        out = transform(f.read())
    if args.dry_run:
        print(f"would write {len(out)} characters to {args.dst}")
    with open(args.dst, "w") as f:
        f.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
