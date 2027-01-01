#!/usr/bin/env python3
"""Compare a baseline and a candidate implementation on generated inputs.

Each implementation is a function that takes one input and returns a result.
The input generator is a function make_input(n, seed) that returns one input
of size n. Functions are given as path/to/file.py:name or package.module:name.

Example:
    python scripts/compare.py \\
        --baseline baseline.py:solve \\
        --candidate candidate.py:solve \\
        --inputs gen.py:make_input \\
        --sizes 0,1,100,10000,1000000

For each size it reports median and best wall time over the repeats, peak
memory allocated through Python during one call (tracemalloc), the speedup
of the candidate over the baseline, and whether the outputs agree. Garbage is
collected before each timed call. Memory is measured in a separate untimed
call, because tracemalloc slows code down; if only that call times out, the
timings are kept and the peak is reported as "timeout".

Each call gets its own copy of the input, so an implementation that mutates
its input cannot affect the other or later repeats. Copying is not included in
the timings.

Python stores a string's hash in the string the first time it is needed, so a
string that was looked up before is faster to look up again. When the input
holds strings, each size is therefore timed in two states, one row each:
"fresh" builds new strings for every call, as when they arrive in a request or
are read from a file, and "reused" passes strings that were hashed before, as
when a program keeps them and looks them up again. The same goes for bytes,
and for tuples from Python 3.14. --input-state picks one state. A win in only
one of them is a conditional win.

Exit status is 1 if any outputs disagree, the check function raises, or the
candidate raises or times out. Baseline failures are reported in the table
but do not fail the run.

Command mode (--cmd) compares two programs in any language instead of two
Python functions. Each program reads one input on stdin and writes its result
to stdout; outputs agree when the bytes are equal, unless --check is given.
--inputs is either a command with {n} and {seed} placeholders that prints one
input, or a Python make_input(n, seed) that returns str or bytes:

    python scripts/compare.py --cmd \\
        --baseline "./baseline" \\
        --candidate "./candidate" \\
        --inputs "python3 gen.py {n} {seed}" \\
        --sizes 0,1,1000,1000000

Commands run through the shell. Times are wall times of the whole process,
start-up included, so measure the noise floor and process start-up by passing
the baseline as both sides, and use sizes where the work dominates. The peak
column is the program's maximum resident set size (Unix only; "-" elsewhere).
A process started from Python counts the harness's own memory towards its
peak, so peaks below a floor of roughly that size cannot be seen; the floor,
measured with an empty command, is printed under the table.
A --check function receives (input, baseline_out, candidate_out) as bytes.
"""

import argparse
import collections
import copy
import gc
import importlib
import importlib.util
import io
import json
import os
import pickle
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
import types


class Timeout(BaseException):
    """Raised by the alarm. A BaseException, so that code under test with a
    broad `except Exception` cannot swallow it and hide a timeout."""


_loaded = {}


def load(spec):
    """Load a function from 'path/to/file.py:name' or 'package.module:name'."""
    if ":" not in spec:
        raise SystemExit(f"expected target:function, got {spec!r}")
    target, name = spec.rsplit(":", 1)
    if target.endswith(".py") or os.sep in target or "/" in target:
        path = os.path.abspath(target)
        if not os.path.isfile(path):
            raise SystemExit(f"file not found: {path}")
        # Unique per path, so baseline/solve.py and candidate/solve.py do not
        # collide. Registered in sys.modules because dataclasses, pickle, and
        # typing look modules up there.
        mod_name = f"_compare_{len(_loaded)}_" + \
            os.path.splitext(os.path.basename(path))[0]
        module = _loaded.get(path)
        if module is None:
            mod_spec = importlib.util.spec_from_file_location(mod_name, path)
            if mod_spec is None or mod_spec.loader is None:
                raise SystemExit(f"cannot load {path}")
            module = importlib.util.module_from_spec(mod_spec)
            sys.modules[mod_name] = module
            sys.path.insert(0, os.path.dirname(path))
            mod_spec.loader.exec_module(module)
            _loaded[path] = module
    else:
        module = importlib.import_module(target)
    try:
        return getattr(module, name)
    except AttributeError:
        raise SystemExit(f"{target} has no attribute {name!r}")


def _on_alarm(signum, frame):
    raise Timeout()


def timed_call(fn, arg, timeout):
    """Call fn(arg) and return (result, seconds). Timeout needs SIGALRM (Unix)."""
    use_alarm = bool(timeout) and hasattr(signal, "SIGALRM")
    if use_alarm:
        previous = signal.signal(signal.SIGALRM, _on_alarm)
        signal.setitimer(signal.ITIMER_REAL, timeout)
    try:
        start = time.perf_counter()
        result = fn(arg)
        elapsed = time.perf_counter() - start
    finally:
        if use_alarm:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
    return result, elapsed


# Types that remember their hash and that copy.deepcopy does not duplicate.
CACHES_HASH = (str, bytes) + ((tuple,) if sys.version_info >= (3, 14) else ())


def hashable(obj):
    """False for a tuple that holds a list, an array, and so on."""
    if not isinstance(obj, tuple):
        return True
    try:
        hash(obj)
    except (TypeError, RecursionError):
        return False
    return True


def hash_caching(inp):
    """List the strings in an input, and anything else that caches its hash.
    Dictionary keys and set members are left out: building the dictionary or
    the set has hashed them already, whatever state the input is in."""
    found, seen, todo = [], set(), [inp]
    while todo:
        obj = todo.pop()
        if type(obj) in CACHES_HASH and hashable(obj):
            found.append(obj)
        if isinstance(obj, (str, bytes, int, float)) or id(obj) in seen:
            continue
        seen.add(id(obj))
        if isinstance(obj, dict):
            todo.extend(obj.values())
        elif isinstance(obj, (list, tuple, collections.deque)):
            todo.extend(obj)
        elif type(obj).__module__ == "numpy":
            if getattr(obj, "dtype", None) == object:
                todo.extend(obj.flat)
        elif not isinstance(obj, (type, types.ModuleType, types.FunctionType)):
            todo.extend(getattr(obj, "__dict__", {}).values())
            for cls in type(obj).__mro__:
                slots = cls.__dict__.get("__slots__", ())
                for name in (slots,) if isinstance(slots, str) else slots:
                    todo.append(getattr(obj, name, None))
    return found


class _Writer(pickle.Pickler):
    """Hands every string to _Reader instead of writing it as part of the input."""

    def persistent_id(self, obj):
        return obj if type(obj) in (str, bytes) else None


class _Reader(pickle.Unpickler):
    """Builds the input again. Each place that held a string gets a string
    object of its own, even where the generator used one object many times."""

    def persistent_load(self, value):
        return (value + (" " if type(value) is str else b" "))[:-1]


def input_states(inp, wanted="both"):
    """Return [(state, make_copy)] for one input. The state is None when it
    makes no difference, because nothing in the input caches its hash."""
    def reused():
        for obj in caching:
            hash(obj)
        return copy.deepcopy(inp)

    def fresh():
        return _Reader(io.BytesIO(data)).load()

    caching = hash_caching(inp)
    if not caching:
        return [(None, lambda: copy.deepcopy(inp))]
    states = [("fresh", fresh), ("reused", reused)]
    file = io.BytesIO()
    try:
        _Writer(file, protocol=pickle.HIGHEST_PROTOCOL).dump(inp)
        data = file.getvalue()
        fresh()
    except Exception as exc:  # the input holds an open file, a lambda, ...
        print(f"note: new strings could not be built for this input "
              f"({type(exc).__name__}: {exc}), so only reused ones were timed",
              file=sys.stderr)
        return states[1:]
    return [s for s in states if wanted in ("both", s[0])]


def measure(fn, make_copy, repeats, timeout):
    """Time fn over several copies of the input, then measure peak memory once.

    Returns peak as None if only the (slower) memory call timed out."""
    times = []
    result = None
    for _ in range(repeats):
        arg = make_copy()
        gc.collect()
        result, elapsed = timed_call(fn, arg, timeout)
        times.append(elapsed)

    arg = make_copy()
    gc.collect()
    tracemalloc.start()
    try:
        timed_call(fn, arg, timeout)
        _, peak = tracemalloc.get_traced_memory()
    except Timeout:
        peak = None
    finally:
        tracemalloc.stop()
    return result, times, peak


def kill_tree(proc):
    """Kill a command and everything it started. Killing the shell alone would
    leave its children running, where they would slow down later timings."""
    if hasattr(os, "killpg"):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        proc.kill()


def run_command(cmd, input_path, timeout):
    """Run a shell command with input_path on stdin. Returns (stdout bytes,
    seconds, peak RSS in bytes or None). Raises Timeout or RuntimeError."""
    with open(input_path, "rb") as stdin, tempfile.TemporaryFile() as stdout, \
            tempfile.TemporaryFile() as stderr:
        start = time.perf_counter()
        # Its own session (Unix), so that kill_tree can reach its children.
        proc = subprocess.Popen(cmd, shell=True, stdin=stdin, stdout=stdout,
                                stderr=stderr, start_new_session=True)
        done = {}

        def wait():
            if hasattr(os, "wait4"):
                _, status, usage = os.wait4(proc.pid, 0)
                done["end"] = time.perf_counter()
                proc.returncode = os.waitstatus_to_exitcode(status)
                # ru_maxrss is in KiB on Linux and in bytes on macOS.
                scale = 1 if sys.platform == "darwin" else 1024
                done["peak"] = usage.ru_maxrss * scale
            else:
                proc.wait()
                done["end"] = time.perf_counter()
                done["peak"] = None

        waiter = threading.Thread(target=wait, daemon=True)
        waiter.start()
        try:
            waiter.join(timeout or None)
        except BaseException:  # interrupted: do not leave the command running
            kill_tree(proc)
            raise
        if waiter.is_alive():
            kill_tree(proc)
            waiter.join()
            raise Timeout()
        if proc.returncode != 0:
            stderr.seek(0)
            err = stderr.read().decode(errors="replace").strip()
            raise RuntimeError(f"exit {proc.returncode}: {err[-200:]}")
        stdout.seek(0)
        return stdout.read(), done["end"] - start, done["peak"]


def run_one_command(cmd, input_path, repeats, timeout):
    try:
        out, times, peak = None, [], None
        for _ in range(repeats):
            out, elapsed, peak_i = run_command(cmd, input_path, timeout)
            times.append(elapsed)
            if peak_i is not None:
                peak = max(peak or 0, peak_i)
    except Timeout:
        return None, {"status": "timeout"}
    except Exception as exc:
        return None, {"status": f"error: {type(exc).__name__}: {exc}"}
    return out, {"status": "ok", "median_s": statistics.median(times),
                 "best_s": min(times), "peak_bytes": peak,
                 "peak_status": "ok" if peak is not None else "-"}


def make_command_input(spec, n, seed):
    """Write one input for command mode to a temporary file; return (path, data)."""
    if re.fullmatch(r"\S+\.py:\w+", spec):
        data = load(spec)(n, seed)
        if isinstance(data, str):
            data = data.encode()
    else:
        cmd = spec.replace("{n}", str(n)).replace("{seed}", str(seed))
        done = subprocess.run(cmd, shell=True, capture_output=True)
        if done.returncode != 0:
            raise SystemExit(f"input command failed: {cmd}\n"
                             f"{done.stderr.decode(errors='replace')[-500:]}")
        data = done.stdout
    fd, path = tempfile.mkstemp(prefix="compare_input_")
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    return path, data


def default_equal(a, b):
    try:
        return bool(a == b)
    except (ValueError, TypeError):
        pass
    try:
        import numpy as np
    except ImportError:
        raise SystemExit("outputs cannot be compared with ==; pass --check")
    return bool(np.array_equal(a, b))


def fmt_time(seconds):
    if seconds is None:
        return "-"
    if seconds < 1e-3:
        return f"{seconds * 1e6:.1f} us"
    if seconds < 1:
        return f"{seconds * 1e3:.2f} ms"
    return f"{seconds:.3f} s"


def fmt_bytes(n):
    if n is None:
        return "-"
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def run_one(fn, make_copy, repeats, timeout):
    try:
        result, times, peak = measure(fn, make_copy, repeats, timeout)
    except Timeout:
        return None, {"status": "timeout"}
    except Exception as exc:  # report any failure of the code under test
        return None, {"status": f"error: {type(exc).__name__}: {exc}"}
    return result, {
        "status": "ok",
        "median_s": statistics.median(times),
        "best_s": min(times),
        "peak_bytes": peak,
        "peak_status": "ok" if peak is not None else "timeout",
    }


def main():
    parser = argparse.ArgumentParser(
        description="Compare a baseline and a candidate implementation.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--cmd", action="store_true",
                        help="compare two shell commands (any language) that read "
                             "stdin and write stdout, instead of Python functions")
    parser.add_argument("--baseline", required=True,
                        help="file.py:function, or a shell command with --cmd")
    parser.add_argument("--candidate", required=True,
                        help="file.py:function, or a shell command with --cmd")
    parser.add_argument("--inputs", required=True,
                        help="file.py:function with signature make_input(n, seed); "
                             "with --cmd also a command using {n} and {seed}")
    parser.add_argument("--sizes", required=True,
                        help="comma-separated input sizes, e.g. 0,1,100,10000")
    parser.add_argument("--check",
                        help="file.py:function with signature check(inp, baseline_out, "
                             "candidate_out) -> bool; default compares with ==")
    parser.add_argument("--repeats", type=int, default=5,
                        help="timed runs per size (default 5)")
    parser.add_argument("--timeout", type=float, default=60.0,
                        help="seconds per call, 0 to disable (default 60; Unix only)")
    parser.add_argument("--seed", type=int, default=0, help="seed passed to make_input")
    parser.add_argument("--input-state", choices=["both", "fresh", "reused"],
                        default="both",
                        help="for inputs that hold strings: time new strings, strings "
                             "hashed before, or both (default); not used with --cmd, "
                             "where every process reads its input anew")
    parser.add_argument("--json", help="also write the results to this JSON file")
    args = parser.parse_args()

    if args.cmd:
        baseline, candidate, make_input = args.baseline, args.candidate, None
    else:
        baseline = load(args.baseline)
        candidate = load(args.candidate)
        make_input = load(args.inputs)
    check = load(args.check) if args.check else None
    sizes = [int(s) for s in args.sizes.split(",") if s.strip()]

    floor = None
    if args.cmd:
        # Commands run in their own session, so a signal sent to the harness
        # does not reach them: turn SIGTERM into an exit that cleans up.
        signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(143))
        fd, empty = tempfile.mkstemp(prefix="compare_input_")
        os.close(fd)
        try:
            floor = run_command(":", empty, args.timeout)[2]
        finally:
            os.remove(empty)

    rows = []
    failed = False

    def add_row(n, state, inp, base_out, base, cand_out, cand):
        nonlocal failed
        if base["status"] == "ok" and cand["status"] == "ok":
            try:
                if check:
                    agree = bool(check(copy.deepcopy(inp), base_out, cand_out))
                elif args.cmd:
                    agree = base_out == cand_out
                else:
                    agree = default_equal(base_out, cand_out)
                outputs = "agree" if agree else "DISAGREE"
            except Exception as exc:  # a broken check must not hide other sizes
                agree = False
                outputs = f"check error: {type(exc).__name__}: {exc}"
            failed |= not agree
        else:
            outputs = "not compared"
        if cand["status"] != "ok":
            failed = True

        speedup = None
        if base.get("median_s") and cand.get("median_s"):
            speedup = base["median_s"] / cand["median_s"]
        rows.append({"n": n, "input_state": state, "baseline": base,
                     "candidate": cand, "speedup": speedup, "outputs": outputs})

    for n in sizes:
        if args.cmd:
            path, inp = make_command_input(args.inputs, n, args.seed)
            try:
                base_out, base = run_one_command(baseline, path, args.repeats,
                                                 args.timeout)
                cand_out, cand = run_one_command(candidate, path, args.repeats,
                                                 args.timeout)
            finally:
                os.remove(path)
            add_row(n, None, inp, base_out, base, cand_out, cand)
        else:
            inp = make_input(n, args.seed)
            for state, make_copy in input_states(inp, args.input_state):
                base_out, base = run_one(baseline, make_copy, args.repeats,
                                         args.timeout)
                cand_out, cand = run_one(candidate, make_copy, args.repeats,
                                         args.timeout)
                add_row(n, state, inp, base_out, base, cand_out, cand)

    def time_cell(side):
        if side["status"] != "ok":
            return side["status"]
        return f"{fmt_time(side['median_s'])} ({fmt_time(side['best_s'])})"

    def peak_cell(side):
        if side["status"] != "ok":
            return side["status"]
        if side["peak_bytes"] is None:
            return side["peak_status"]
        return fmt_bytes(side["peak_bytes"])

    # The column appears only when the state of the input matters.
    stated = any(r["input_state"] for r in rows)
    print(f"| n | {'input | ' if stated else ''}baseline median (best) | "
          "candidate median (best) | speedup | "
          "baseline peak | candidate peak | outputs |")
    print("|---" * (8 if stated else 7) + "|")
    for r in rows:
        b, c = r["baseline"], r["candidate"]
        speed = f"{r['speedup']:.3g}x" if r["speedup"] else "-"
        state = f" {r['input_state'] or '-'} |" if stated else ""
        print(f"| {r['n']} |{state} {time_cell(b)} | {time_cell(c)} | {speed} | "
              f"{peak_cell(b)} | {peak_cell(c)} | {r['outputs']} |")
    if args.cmd:
        print(f"\nrepeats={args.repeats} seed={args.seed} mode=command"
              "  speedup = baseline median / candidate median"
              "  peak = maximum resident set size; times include process start-up")
        if floor is not None:
            print(f"peak floor (an empty command): {fmt_bytes(floor)}; "
                  "peaks at this level only say the program used no more")
    else:
        print(f"\nrepeats={args.repeats} seed={args.seed} python={sys.version.split()[0]}"
              "  speedup = baseline median / candidate median")
        if stated:
            print("input: fresh = new strings for every call; reused = strings "
                  "whose hash was computed before")

    if args.json:
        with open(args.json, "w") as fh:
            json.dump({"repeats": args.repeats, "seed": args.seed,
                       "mode": "command" if args.cmd else "python", "rows": rows},
                      fh, indent=2)

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
