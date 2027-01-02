#!/usr/bin/env python3
"""PreToolUse hook: stop compare.py runs until the criteria are written down.

marcopolo's step 6 says to save the pre-committed criteria to PRECOMMIT.md
before the first probe. This hook reads the Bash command Claude is about to
run. If it calls marcopolo's compare.py with two different sides and there is
no PRECOMMIT.md with something in it in the working directory (or a directory
the command changes into), it blocks the command and says why. Runs that pass
the same program as both sides measure the noise floor and are always allowed.

The harness needs --baseline, --candidate, --inputs and --sizes, so a
compare.py called without all four is someone else's script and is left alone.
Anything this hook cannot parse is allowed, so it never gets in the way of
unrelated work.
"""
import json
import os
import shlex
import sys

FLAGS = ("--baseline", "--candidate", "--inputs", "--sizes")


def split_commands(text):
    """Split a shell command line into simple commands, each a list of words."""
    text = text.replace("\\\n", " ").replace("\n", " ; ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    commands = [[]]
    for word in lexer:
        if word and set(word) <= set("();<>|&"):
            commands.append([])
        else:
            commands[-1].append(word)
    return [c for c in commands if c]


def value(words, flag):
    for i, w in enumerate(words):
        if w == flag and i + 1 < len(words):
            return words[i + 1]
        if w.startswith(flag + "="):
            return w.split("=", 1)[1]
    return None


def compares_candidate(words):
    if not any(os.path.basename(w) == "compare.py" for w in words):
        return False
    baseline, candidate, inputs, sizes = (value(words, f) for f in FLAGS)
    if None in (baseline, candidate, inputs, sizes):
        return False
    return baseline != candidate


def has_criteria(directory):
    try:
        with open(os.path.join(directory, "PRECOMMIT.md"), encoding="utf-8",
                  errors="replace") as fh:
            return bool(fh.read().strip())
    except OSError:
        return False


def main():
    try:
        # Bytes, because Python on Windows would not read piped text as UTF-8.
        event = json.load(sys.stdin.buffer)
        command = event.get("tool_input", {}).get("command", "")
        cwd = event.get("cwd") or os.getcwd()
        if "compare.py" not in command:
            return 0
        commands = split_commands(command)
    except Exception:
        return 0

    dirs = [cwd]
    for words in commands:
        if words[0] == "cd" and len(words) > 1:
            dirs.append(os.path.join(dirs[-1], os.path.expanduser(words[1])))
        elif compares_candidate(words) and not any(map(has_criteria, dirs)):
            break
    else:
        return 0

    print("marcopolo: write the pre-committed criteria to PRECOMMIT.md in the "
          "working directory, as a step of its own, before comparing a "
          "candidate with the baseline (step 6): the metric, the sizes, the "
          "win threshold above the noise floor, and what rules each candidate "
          "out. Measuring the noise floor (the baseline passed as both sides) "
          "is allowed without it.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
