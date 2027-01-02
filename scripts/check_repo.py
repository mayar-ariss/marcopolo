#!/usr/bin/env python3
"""Repository checks run by CI: manifests, eval files, the compact rules and the harness."""
import json, os, pathlib, re, shlex, subprocess, sys, tempfile, time

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
errors = []

for path in [*(ROOT / ".claude-plugin").glob("*.json"), ROOT / "hooks/hooks.json"]:
    try:
        json.loads(path.read_text())
    except ValueError as e:
        errors.append(f"{path.name}: invalid JSON ({e})")

for case in sorted((ROOT / "evals").iterdir()):
    for name in ("case.yaml", "prompt.md"):
        if not (case / name).exists():
            errors.append(f"{case.name}: missing {name}")
    yaml.safe_load((case / "case.yaml").read_text())
    for grader in sorted((case / "graders").glob("*.md")):
        meta = yaml.safe_load(grader.read_text().split("---")[1])
        if meta.get("type") == "regex":
            re.compile(meta["pattern"])

agents = (ROOT / "AGENTS.md").read_text()
cursor = (ROOT / ".cursor/rules/marcopolo.mdc").read_text().split("---\n", 2)[2].lstrip("\n")
if agents != cursor:
    errors.append(".cursor/rules/marcopolo.mdc has drifted from AGENTS.md")

# claude.ai documents a limit of 200 characters for a skill's description. A
# doubled backslash at the end of a line breaks a command when it is pasted.
skill = (ROOT / "SKILL.md").read_text()
description = yaml.safe_load(skill.split("---\n")[1])["description"]
if len(description) > 200:
    errors.append(f"SKILL.md: description is {len(description)} characters, over 200")
for path in [ROOT / "SKILL.md", ROOT / "README.md", *(ROOT / "commands").glob("*.md")]:
    if re.search(r"\\\\$", path.read_text(), re.M):
        errors.append(f"{path.name}: a command line ends in two backslashes")

with tempfile.TemporaryDirectory() as tmp:
    t = pathlib.Path(tmp)
    (t / "base.py").write_text("def solve(xs):\n    return sorted(xs)\n")
    (t / "wrong.py").write_text("def solve(xs):\n    return list(xs)\n")
    (t / "gen.py").write_text(
        "import random\ndef make_input(n, seed):\n    r = random.Random(seed)\n    return [r.randrange(100) for _ in range(n)]\n")
    harness = str(ROOT / "scripts/compare.py")
    common = ["--inputs", "gen.py:make_input", "--sizes", "0,1,100,1000", "--repeats", "2"]
    same = subprocess.run([sys.executable, harness, "--baseline", "base.py:solve", "--candidate", "base.py:solve", *common], cwd=t)
    if same.returncode != 0:
        errors.append("compare.py failed on a candidate identical to the baseline")
    wrong = subprocess.run([sys.executable, harness, "--baseline", "base.py:solve", "--candidate", "wrong.py:solve", *common],
                           cwd=t, stdout=subprocess.DEVNULL)
    if wrong.returncode != 1:
        errors.append("compare.py did not report a candidate whose outputs disagree")

    # Strings keep their hash, so an input that holds them is timed in two
    # states. In the fresh one, no call may see a string object again, not even
    # within one input. Each solution reports the repeats it saw.
    (t / "strings.py").write_text(
        "kept = []\n"
        "def make_input(n, seed):\n    return ['the same string'] * n\n"
        "def solve(xs):\n"
        "    again = len({id(x) for x in xs} | {id(x) for x in kept}) < len(xs) + len(kept)\n"
        "    kept.extend(xs)\n    return again\n")
    for state, again in (("fresh", False), ("reused", True)):
        (t / "state.py").write_text(f"def check(inp, a, b):\n    return a is b is {again}\n")
        run = subprocess.run([sys.executable, harness, "--baseline", "strings.py:solve", "--candidate", "strings.py:solve",
                              "--inputs", "strings.py:make_input", "--sizes", "50", "--input-state", state,
                              "--check", "state.py:check"], cwd=t, capture_output=True, text=True)
        if run.returncode != 0 or f"| 50 | {state} |" not in run.stdout:
            errors.append(f"compare.py --input-state {state} did not pass {state} strings")
    both = subprocess.run([sys.executable, harness, "--baseline", "strings.py:solve", "--candidate", "strings.py:solve",
                           "--inputs", "strings.py:make_input", "--sizes", "50"], cwd=t, capture_output=True, text=True)
    if "| fresh |" not in both.stdout or "| reused |" not in both.stdout:
        errors.append("compare.py did not time both input states by default")
    plain = subprocess.run([sys.executable, harness, "--baseline", "base.py:solve", "--candidate", "base.py:solve", *common],
                           cwd=t, capture_output=True, text=True)
    if "fresh" in plain.stdout:
        errors.append("compare.py timed two input states for an input without strings")

    # Command mode: two programs that read stdin and write stdout.
    py = shlex.quote(sys.executable)
    (t / "sort_cmd.py").write_text(
        "import sys\nxs = sorted(int(x) for x in sys.stdin.read().split())\n"
        "sys.stdout.write(''.join(f'{x}\\n' for x in xs))\n")
    (t / "cat_cmd.py").write_text("import sys\nsys.stdout.write(sys.stdin.read())\n")
    (t / "gen_cmd.py").write_text(
        "import random, sys\nn, seed = int(sys.argv[1]), int(sys.argv[2])\n"
        "r = random.Random(seed)\nsys.stdout.write(''.join(f'{r.randrange(100)}\\n' for _ in range(n)))\n")
    cmd_common = ["--cmd", "--inputs", f"{py} gen_cmd.py {{n}} {{seed}}", "--sizes", "0,1,100,1000", "--repeats", "2"]
    same = subprocess.run([sys.executable, harness, "--baseline", f"{py} sort_cmd.py",
                           "--candidate", f"{py} sort_cmd.py", *cmd_common], cwd=t)
    if same.returncode != 0:
        errors.append("compare.py --cmd failed on a candidate identical to the baseline")
    wrong = subprocess.run([sys.executable, harness, "--baseline", f"{py} sort_cmd.py",
                            "--candidate", f"{py} cat_cmd.py", *cmd_common],
                           cwd=t, stdout=subprocess.DEVNULL)
    if wrong.returncode != 1:
        errors.append("compare.py --cmd did not report a candidate whose outputs disagree")

    # A command that times out must not leave its children running.
    if os.name == "posix":
        late = f"cat | (sleep 3; touch {shlex.quote(str(t / 'late'))})"
        subprocess.run([sys.executable, harness, "--cmd", "--baseline", "cat", "--candidate", late,
                        "--inputs", f"{py} gen_cmd.py {{n}} {{seed}}", "--sizes", "1",
                        "--repeats", "1", "--timeout", "1"], cwd=t, stdout=subprocess.DEVNULL)
        time.sleep(3)
        if (t / "late").exists():
            errors.append("compare.py --cmd left a timed-out command running")

    # The pre-commit guard: blocks a candidate run without PRECOMMIT.md,
    # allows noise-floor runs and unrelated commands.
    guard = str(ROOT / "scripts/precommit_guard.py")
    def guard_exit(command):
        event = json.dumps({"tool_input": {"command": command}, "cwd": str(t)})
        return subprocess.run([sys.executable, guard], input=event, text=True,
                              capture_output=True).returncode
    run = "python compare.py --baseline base.py:solve --candidate {} --inputs gen.py:make_input --sizes 1"
    if guard_exit("ls -la") != 0:
        errors.append("precommit_guard.py blocked an unrelated command")
    if guard_exit(run.format("base.py:solve")) != 0:
        errors.append("precommit_guard.py blocked a noise-floor run")
    if guard_exit(run.format("wrong.py:solve")) != 2:
        errors.append("precommit_guard.py allowed a candidate run without PRECOMMIT.md")
    if guard_exit(run.format("base.py:solve") + " && " + run.format("wrong.py:solve")) != 2:
        errors.append("precommit_guard.py missed a candidate run after a noise-floor run")
    if guard_exit("python tools/compare.py --baseline main.json --candidate pr.json") != 0:
        errors.append("precommit_guard.py blocked another project's compare.py")
    (t / "PRECOMMIT.md").write_text("\n")
    if guard_exit(run.format("wrong.py:solve")) != 2:
        errors.append("precommit_guard.py accepted an empty PRECOMMIT.md")
    (t / "PRECOMMIT.md").write_text("criteria\n")
    if guard_exit(run.format("wrong.py:solve")) != 0:
        errors.append("precommit_guard.py blocked a candidate run with PRECOMMIT.md")

    # The draft guard: in a marcopolo run, blocks the critic until Claude has
    # posted a draft report. Lines follow Claude Code's session file.
    guard2 = str(ROOT / "scripts/draft_guard.py")
    def said(role, **block):
        return json.dumps({"type": role, "message": {"role": role, "content": [block]}})
    def critic_exit(*lines, agent="marcopolo:critic", path=t / "session.jsonl"):
        (t / "session.jsonl").write_text("\n".join(lines) + "\n")
        event = json.dumps({"tool_input": {"subagent_type": agent}, "transcript_path": str(path)})
        return subprocess.run([sys.executable, guard2], input=event, text=True,
                              capture_output=True).returncode
    start = said("assistant", type="tool_use", name="Skill", input={"skill": "marcopolo:marcopolo"})
    skill = said("user", type="text", text=(ROOT / "SKILL.md").read_text())
    announced = said("assistant", type="text", text="Not yet reviewed. The review is starting.")
    draft = said("assistant", type="text", text="**NOT YET REVIEWED**\n\n**Verdict:** win")
    critique = said("user", type="text", text="<command-name>/marcopolo:critique</command-name>")
    if critic_exit(start, skill, announced) != 2:
        errors.append("draft_guard.py allowed the critic without a draft report in the chat")
    if critic_exit(start, skill, draft, start) != 2:
        errors.append("draft_guard.py accepted the draft of an earlier run")
    if critic_exit(start, skill, draft) != 0:
        errors.append("draft_guard.py blocked the critic after the draft was posted")
    if critic_exit(start, skill, critique) != 0 or critic_exit(announced) != 0:
        errors.append("draft_guard.py blocked the critic outside a marcopolo run")
    if critic_exit(start, agent="Explore") != 0:
        errors.append("draft_guard.py blocked another agent")
    if critic_exit(start, "{not json", path=t / "missing.jsonl") != 0:
        errors.append("draft_guard.py blocked the critic when it could not read the session")

    # Claude Code sends hooks UTF-8. Python on Windows reads piped text as
    # cp1252, which cannot decode every byte of it.
    windows = dict(os.environ, PYTHONIOENCODING="cp1252")
    folder = t / "Índice"
    folder.mkdir()
    (folder / "session.jsonl").write_text(start + "\n")
    quoted = run.format("wrong.py:solve") + " # “quoted” ←"
    for name, hook, event in (
            ("draft_guard.py", guard2, {"tool_input": {"subagent_type": "marcopolo:critic", "prompt": "“quoted” ←"},
                                        "transcript_path": str(folder / "session.jsonl")}),
            ("precommit_guard.py", guard, {"tool_input": {"command": quoted}, "cwd": str(folder)})):
        code = subprocess.run([sys.executable, hook], input=json.dumps(event, ensure_ascii=False).encode(),
                              env=windows, capture_output=True).returncode
        if code != 2:
            errors.append(f"{name} let a call through that had characters outside cp1252")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("all checks passed")
