#!/usr/bin/env python3
"""Repository checks run by CI: manifests, eval files, the compact rules and the harness."""
import json, pathlib, re, subprocess, sys, tempfile

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
errors = []

for path in (ROOT / ".claude-plugin").glob("*.json"):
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

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("all checks passed")
