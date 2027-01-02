#!/usr/bin/env python3
"""PreToolUse hook: stop the critic until the draft report is in the chat.

marcopolo's step 10 says to post a draft of the report, marked "not yet
reviewed", before the independent review. The review can take many minutes,
and if the session ends first the draft is all the user gets. This hook runs
when Claude calls an agent. If the agent is marcopolo:critic, it reads the
session file and blocks the call when Claude has not posted the draft since
the marcopolo run began.

A draft is one message from Claude that has the words "not yet reviewed" and a
line that starts with "Verdict". The words alone do not count, because a line
such as "not yet reviewed, starting the review" tells the user nothing. Only
Claude's own text counts: the skill's instructions contain the same words.

The critic can also be used without a run, through /marcopolo:critique or by
asking for it, and then there is no report to draft, so the call is allowed.
Anything this hook cannot read or parse is allowed too.
"""
import json
import re
import sys
import time

# The session file is written a moment after the message it records, so a
# draft sent together with the call to the critic may not be in it yet.
WAIT_SECONDS = 2.0

RUN = re.compile(r"(?:[\w-]+:)?marcopolo")
CRITIQUE = re.compile(r"(?:[\w-]+:)?critique")
COMMAND = re.compile(r"<command-name>/?([^<]+)</command-name>")
VERDICT = re.compile(r"^\W*verdict\b", re.IGNORECASE | re.MULTILINE)


def is_draft(text):
    words = re.sub(r"[\W_]+", " ", text).lower()
    return "not yet reviewed" in words and bool(VERDICT.search(text))


def blocks(line):
    """Return (role, content blocks) for a message of the main conversation."""
    entry = json.loads(line)
    if entry.get("type") not in ("user", "assistant") or entry.get("isSidechain"):
        return None, []
    content = entry["message"]["content"]
    if isinstance(content, str):
        content = [{"type": "text", "text": content}]
    return entry["type"], content


def draft_missing(path):
    """True if a marcopolo run is under way and has no draft in the chat yet."""
    running = drafted = False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if "marcopolo" not in line and "reviewed" not in line.lower():
                continue
            try:
                role, content = blocks(line)
                for block in content:
                    started = None
                    if role == "assistant" and block["type"] == "text":
                        drafted = drafted or is_draft(block["text"])
                    elif role == "assistant" and block["type"] == "tool_use":
                        if block["name"] == "Skill":
                            started = block["input"].get("skill", "")
                    elif role == "user" and block["type"] == "text":
                        command = COMMAND.search(block["text"])
                        started = command and command.group(1).strip()
                    if started and RUN.fullmatch(started):
                        running, drafted = True, False
                    elif started and CRITIQUE.fullmatch(started):
                        running = False
            except (ValueError, KeyError, TypeError, AttributeError):
                continue  # a line still being written, or one of another kind
    return running and not drafted


def main():
    try:
        # Bytes, because Python on Windows would not read piped text as UTF-8.
        event = json.load(sys.stdin.buffer)
        if event["tool_input"].get("subagent_type") != "marcopolo:critic":
            return 0
        if event.get("agent_id"):
            return 0  # called by another agent, whose messages are not in the chat
        give_up = time.monotonic() + WAIT_SECONDS
        while draft_missing(event["transcript_path"]):
            if time.monotonic() > give_up:
                break
            time.sleep(0.1)
        else:
            return 0
    except Exception:
        return 0

    print("marcopolo: post the draft report in the chat first (step 10), as a "
          "message of its own, and then call the critic again. Write the whole "
          "step 11 report as message text, with the words \"not yet reviewed\" "
          "at the top and the verdict block at the end. Saving it to a file, or "
          "saying that a review is starting, does not count: the review can "
          "take many minutes, and until it ends the draft is all the user has.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
