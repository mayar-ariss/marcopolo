#!/usr/bin/env python3
"""PreToolUse hook: stop compare.py runs until the criteria are written down.

marcopolo's step 6 says to save the pre-committed criteria to PRECOMMIT.md
before the first probe. This hook reads the Bash command Claude is about to
run. If it calls compare.py with two different sides and no PRECOMMIT.md
exists in the working directory (or a directory the command changes into),
it blocks the command and says why. Runs that pass the baseline as both
sides measure the noise floor and are always allowed. Anything this hook
cannot parse is allowed, so it never gets in the way of unrelated work.
"""
import json
import os
import shlex
import sys


def main():
    try:
        event = json.load(sys.stdin)
        command = event.get("tool_input", {}).get("command", "")
        cwd = event.get("cwd") or os.getcwd()
    except Exception:
        return 0
    if "compare.py" not in command:
        return 0
    try:
        words = shlex.split(command)
    except ValueError:
        return 0

    def value(flag):
        for i, w in enumerate(words):
            if w == flag and i + 1 < len(words):
                return words[i + 1]
            if w.startswith(flag + "="):
                return w.split("=", 1)[1]
        return None

    baseline, candidate = value("--baseline"), value("--candidate")
    if baseline is None or candidate is None or baseline == candidate:
        return 0

    dirs = [cwd]
    for i, w in enumerate(words[:-1]):
        if w == "cd":
            dirs.append(os.path.join(cwd, os.path.expanduser(words[i + 1])))
    if any(os.path.isfile(os.path.join(d, "PRECOMMIT.md")) for d in dirs):
        return 0

    print("marcopolo: write the pre-committed criteria to PRECOMMIT.md in the "
          "working directory before comparing a candidate with the baseline "
          "(step 6): the metric, the sizes, the win threshold above the noise "
          "floor, and what rules each candidate out. Measuring the noise floor "
          "(the baseline passed as both sides) is allowed without it.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
