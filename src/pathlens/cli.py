import argparse
import json
import subprocess
import sys

from pathlens.lab import execute


def main():
    parser = argparse.ArgumentParser(description="PathLens M1")
    parser.add_argument(
        "action",
        choices="doctor plan up status ping inject-loss clear-loss down".split(),
    )
    parser.add_argument("--count", type=int, default=200)
    args = parser.parse_args()
    if not 1 <= args.count <= 2000:
        parser.error("count must be between 1 and 2000")
    try:
        print(json.dumps(execute(args.action, args.count), indent=2))
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        print(json.dumps(dict(error=str(error))), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
