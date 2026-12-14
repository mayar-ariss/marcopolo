#!/usr/bin/env python3
"""Repository checks run by CI: manifests, eval files, the compact rules and the harness."""
import json, pathlib, re, shlex, subprocess, sys, tempfile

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
    (t / "PRECOMMIT.md").write_text("criteria\n")
    if guard_exit(run.format("wrong.py:solve")) != 0:
        errors.append("precommit_guard.py blocked a candidate run with PRECOMMIT.md")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("all checks passed")
