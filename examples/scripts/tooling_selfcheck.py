#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tooling_selfcheck.py - the gate that RUNS the tests guarding your knowledge-base tooling.

THE PROBLEM. Once the scripts that keep a KB honest live inside the vault (see the
blueprint's "the tooling has to live in the vault" rule), they need tests - and those
tests need someone to run them. In practice nobody does. A test suite nobody runs rots
silently: it does not fail, it simply stops being evidence, and you find out months later
that the gate you trusted has been vacuous for weeks.

THE FIX. Two layers, and neither of them asks an agent to remember anything:

  1. **A runner that DISCOVERS its own suite.** Every `*/attachments/test_*.py` in the
     vault is picked up and run. There is deliberately no hand-maintained list of tests -
     a list you must remember to append to is the same failure mode one level up. Add a
     tool with a test beside it and it is in the suite; that is the whole registration
     protocol.
  2. **A `Stop` hook that calls the runner at the end of every agent turn.** Nothing
     changed since the last green run -> it exits in ~0.2s having done nothing. Tooling
     was touched and a suite is red -> **exit 2**, which blocks the turn from ending and
     hands the failure back to the model to fix.

"Changed" means the CONTENT changed (size plus a hash) of any `attachments/*.py` (tools
included: editing a tool invalidates yesterday's green run just as much as editing its
test), compared against the fingerprint of the last GREEN run. The modification time is
only a shortcut that saves re-reading a file; it never decides. A sync client, a restore
or a checkout rewrites timestamps without touching a byte, and a gate that reads that as
"everything changed" re-runs the whole suite on every turn. That marker is a per-machine, per-vault,
per-interpreter cache kept OUTSIDE the vault: two machines edit at different times, and a
marker inside a synced folder is one more file for the sync to conflict over. The default
filename includes hashes of the canonical vault root and the Python runtime, so neither
two vaults nor two interpreters on one host can read or overwrite each other's coverage
mark. An explicitly shared state still stores the runtime fingerprint and reruns when the
interpreter changes. Losing the cache costs one redundant run and can never produce a
wrong answer.

THREE SAFETY RULES, each learned the hard way:
  * **One runner at a time** (a lock). Suites that exercise a vault by mutating real
    documents and restoring them will corrupt each other if two runs overlap. If the lock
    is taken, skip the run entirely rather than queue - the green marker is not written,
    so the next turn tries again.
  * **A red run never updates the green marker.** Otherwise the gate goes quiet
    immediately after the first failure - exactly when you need it loudest.
  * **Fail open, and never loop.** Unknown payload, no vault, runner error -> allow. If
    the hook already blocked once in this turn (`stop_hook_active`), report but let the
    turn end. A gate that can trap a session is a gate someone disables permanently.

MEASURE THE SUITE, DO NOT ASK IT. A zero exit proves nothing was raised; it does not
prove anything was checked. A suite that skips quietly (`if not condition: pass`), or that
loses assertions to a careless edit, still exits zero while the gate stamps another green
run over coverage that has evaporated. So every suite prints ONE LINE PER ASSERTION, the
runner counts those lines, and a count below the last green run BLOCKS - deleting five
cases and silently skipping five look identical from outside, and a drop is an observable
fact rather than an intent to be guessed. The way out is not to switch the gate off but
`accept --reason "..."`, which lowers the mark and records why.

And because a gate built on deltas cannot see the value that has no delta, a suite that
runs green while printing no assertion at all is refused too - its count is 0, and 0
cannot fall. That one gets NO acceptance path: lowering a mark concedes coverage fell for
a reason, while silence means the instrument never reached that suite at all.

BROKEN CODE IS NOT BROKEN MEASUREMENT. A suite can be red for reasons that have nothing
to do with the code it tests, and reporting those as ordinary failures sends people to
edit healthy code. Two get their own verdict:
  * `MISSING-LIB` - the interpreter running the tests lacks a library.
  * `LOCKED-FILE` - a document the suite reads is held open by a desktop application.
Both BLOCK exactly as hard as a red suite and record no green mark; the label only steers
the repair. Both are earned by RE-DERIVING the fact at classification time (re-opening the
file, reading the suite's own declaration) rather than by pattern-matching the error text
- a fixture can print any string it likes, and the same exception arrives from causes the
label does not cover. A verdict a gate states as fact must be measured, not parsed.

A SUITE TOO SLOW FOR ITS HOOK IS A GATE THAT NEVER FINISHES. Suites accumulate; a serial
run that once took a minute outgrows the hook's time limit, and from then on the gate
reports "not finished" instead of a verdict. `--jobs N` (or KB_TOOLING_JOBS) runs suites
N at a time. It is opt-in, because it is only safe for suites that keep to their own
temp directory, and three rules keep it honest:
  * A suite that mutates REAL vault documents says so with a comment line
    `# selfcheck: exclusive`. Those run alone, after the parallel phase, so no other suite
    reads a document while it is deliberately broken.
  * A suite that is red in the parallel phase is RE-RUN ALONE, and that second result is
    the verdict. Load makes file operations fail in ways that say nothing about the code;
    a real defect is red both times.
  * The re-run is PRINTED (`~ RE-RUN ALONE ...`). A retry nobody can see hides a suite
    that only breaks under load; the same name appearing run after run is the signal.

USAGE
    tooling_selfcheck.py run [--if-stale]     # run everything; exit 1 if any suite fails
    tooling_selfcheck.py list                 # suites found + tools with no test beside them
    tooling_selfcheck.py hook-stop            # for the Stop hook (payload on stdin)
    tooling_selfcheck.py accept --reason "."  # lower the coverage mark, on the record
    tooling_selfcheck.py forget               # drop the green marker, forcing a full run

Flags: --vault PATH - --state PATH - --timeout SECONDS (default 300, per suite) - --json
       --jobs N (suites at a time; default 1, or KB_TOOLING_JOBS)
Kill switch: KB_TOOLING_GATE_OFF=1 (the hook allows everything; the runner still works).

Exit: 0 = green / nothing to do - 1 = a suite FAILED, could not be measured, or coverage
fell - 2 = HOOK BLOCKED the turn.
Python 3.8+, standard library only.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:                            # noqa: BLE001
        pass

HOST = socket.gethostname().split(".")[0] or "unknown"
SKIP_DIRS = {".git", ".obsidian", ".claims", ".trash", "__pycache__", "node_modules",
             "backup", "vendor"}
TEST_RE = re.compile(r"(?i)^test_.*\.py$")
ROOT_MARKERS = [m for m in (os.environ.get("KB_CLAIM_ROOT_MARKER"), ".obsidian", ".kb-root") if m]
# Where "vault tooling" is declared to live. The missing-test report is scoped to these
# so one-off scripts elsewhere in the vault are not counted as test debt. Override with
# KB_TOOLING_ROOTS="Ops,Meta" (empty = report on the whole vault).
_roots = os.environ.get("KB_TOOLING_ROOTS")
TOOLING_ROOTS = tuple(r.strip() for r in _roots.split(",") if r.strip()) if _roots is not None \
    else ("Ops",)
DEFAULT_TIMEOUT = int(os.environ.get("KB_TOOLING_TIMEOUT") or 300)


# -------------------------------------------------------------------------- basics

def find_vault(start: Path):
    try:
        cands = [start, *start.parents]
    except (OSError, ValueError):
        return None
    for cand in cands:
        for marker in ROOT_MARKERS:
            try:
                if (cand / marker).exists():
                    return cand
            except OSError:
                continue
    return None


def is_vault(p) -> bool:
    return bool(p) and any((Path(p) / m).exists() for m in ROOT_MARKERS)


def _vault_key(vault: Path) -> str:
    """Stable, filesystem-aware namespace without exposing the vault path in a filename."""
    try:
        root = os.path.normcase(str(vault.resolve()))
    except (OSError, RuntimeError):
        root = os.path.normcase(os.path.abspath(os.fspath(vault)))
    return hashlib.sha256(root.encode("utf-8")).hexdigest()[:16]


def runtime_fingerprint() -> dict:
    """Identity of the Python ACTUALLY running the gate, kept only in outside state."""
    def canonical(path) -> str:
        try:
            return os.path.normcase(str(Path(path).resolve()))
        except (OSError, RuntimeError, ValueError):
            return os.path.normcase(os.path.abspath(os.fspath(path)))

    impl = getattr(sys, "implementation", None)
    return {
        "executable": canonical(sys.executable),
        "prefix": canonical(sys.prefix),
        "base_prefix": canonical(getattr(sys, "base_prefix", sys.prefix)),
        "implementation": getattr(impl, "name", "python"),
        "cache_tag": getattr(impl, "cache_tag", ""),
        "version": list(sys.version_info[:3]),
    }


def _interpreter_key() -> str:
    """Stable short namespace that does not expose the interpreter path in a filename."""
    raw = json.dumps(runtime_fingerprint(), ensure_ascii=True, sort_keys=True,
                     separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def state_path(vault: Path, explicit: str = "") -> Path:
    """Per-machine, per-vault, per-interpreter cache outside the vault."""
    if explicit:
        return Path(explicit)
    env = os.environ.get("KB_TOOLING_STATE")
    if env:
        return Path(env)
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") \
        or os.path.join(os.path.expanduser("~"), ".cache")
    return Path(base) / "kb-tooling-selfcheck" / (
        "state-%s-%s-%s.json" % (HOST, _vault_key(vault), _interpreter_key()))


def gate_off() -> bool:
    return (os.environ.get("KB_TOOLING_GATE_OFF") or "").strip() not in ("", "0", "false", "no")


def walk_attachments(vault: Path):
    """Every .py living in a directory named `attachments`."""
    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
        if os.path.basename(root).lower() != "attachments":
            continue
        for name in files:
            if name.lower().endswith(".py"):
                yield Path(root) / name


def discover(vault: Path):
    """The suite is whatever matches `attachments/test_*.py`. Sorted, so two machines
    run the same suites in the same order."""
    return sorted((p for p in walk_attachments(vault) if TEST_RE.match(p.name)),
                  key=lambda p: str(p).lower())


def tools_without_test(vault: Path):
    out = []
    for p in walk_attachments(vault):
        if TEST_RE.match(p.name):
            continue
        rel = str(p.relative_to(vault)).replace("\\", "/")
        if TOOLING_ROOTS and not any(rel.startswith(r + "/") for r in TOOLING_ROOTS):
            continue
        if not (p.parent / ("test_%s" % p.name)).is_file():
            out.append(rel)
    return sorted(out)


def _content_hash(p: Path) -> str:
    try:
        return hashlib.sha1(p.read_bytes()).hexdigest()
    except OSError:
        return ""


def signature(vault: Path, previous=None) -> dict:
    """Fingerprint of ALL tooling: touching a tool invalidates the last green run just as
    much as touching a test.

    Each entry is `[mtime_ns, size, sha1]`, and what DECIDES "changed" is the content
    (`size` + `sha1`) - see `changed_files`. Seen in practice: a sync client stripped the
    sub-second part from the timestamps of more than half the tooling files and left every
    byte alone. A timestamp fingerprint called all of them changed, shared tooling among
    them, so every turn became a full run that no longer fitted inside the hook - and the
    gate could not get back to green by itself.

    The timestamp survives only as a shortcut: an entry of `previous` with the same
    `mtime_ns` and `size` lends its stored hash and the file is not read, so the quiet path
    still costs one `stat` per file."""
    previous = previous if isinstance(previous, dict) else {}
    sig = {}
    for p in walk_attachments(vault):
        try:
            st = p.stat()
        except OSError:
            continue
        rel = str(p.relative_to(vault)).replace("\\", "/")
        old = previous.get(rel)
        if (isinstance(old, list) and len(old) >= 3
                and old[0] == st.st_mtime_ns and old[1] == st.st_size):
            digest = old[2]
        else:
            digest = _content_hash(p)
        sig[rel] = [st.st_mtime_ns, st.st_size, digest]
    return sig


def changed_files(old: dict, new: dict) -> set:
    """Files whose CONTENT differs between two fingerprints (added and removed count too).

    An entry with no hash is a mark written by an earlier release: there is no content to
    compare, so it is treated as changed and the next green run rewrites the mark. Guessing
    "unchanged" from a format this code cannot read would be the quiet failure."""
    old = old if isinstance(old, dict) else {}
    new = new if isinstance(new, dict) else {}
    out = set()
    for k in old.keys() | new.keys():
        a, b = old.get(k), new.get(k)
        if not isinstance(a, list) or not isinstance(b, list) or len(a) < 3 or len(b) < 3 \
                or not a[2] or not b[2] or a[1:3] != b[1:3]:
            out.add(k)
    return out


def load_state(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(path: Path, data: dict) -> bool:
    """Write the mark. A failed write must not break the gate (a lost cache only costs a
    redundant run), but it returns False so that `accept` - the one path where a lost
    write loses a decision - cannot report "accepted"."""
    tmp = path.with_name(path.name + ".tmp-%d" % os.getpid())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(str(tmp), str(path))
        return True
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def read_back_acceptance(path: Path, mark: dict) -> bool:
    """Re-read the mark from DISK after `accept`: the counts and the record must be there.

    A printed "accepted" is not evidence; the file is. Seen in practice: a write-up said
    the mark was lowered while the state the real gate reads still held the old mark and
    no record at all."""
    st = load_state(path)
    if st.get("counts") != mark.get("counts"):
        return False
    want = (mark.get("accepted") or [])[-1:]
    return not want or (st.get("accepted") or [])[-1:] == want


def stale(vault: Path, path: Path):
    """(should_run, reason) - current fingerprint vs. the last GREEN run."""
    st = load_state(path)
    old = st.get("signature")
    if not isinstance(old, dict) or not old:
        return True, "no green run recorded on this machine yet"
    runtime_old = st.get("runtime")
    runtime_now = runtime_fingerprint()
    if runtime_old != runtime_now:
        if not isinstance(runtime_old, dict):
            return True, "the old green mark has no interpreter fingerprint"
        return True, "the interpreter running the gate changed"
    cur = signature(vault, old)
    changed = sorted(changed_files(old, cur))
    if not changed:
        return False, "nothing changed since the green run of %s" % (
            time.strftime("%d %b %H:%M", time.localtime(st.get("last_ok") or 0)))
    return True, "changed: " + ", ".join(changed[:3]) + ("..." if len(changed) > 3 else "")


# ------------------------------------------- broken code vs. broken measurement

# Import name -> PyPI package, written down because it cannot be derived. A module that is
# NOT in this table is never turned into `pip install <module>`: guessing "package name ==
# module name" would invite installing whatever stranger happens to own that name on PyPI
# (an internal helper of yours, another app's module, a typo), and the right package for
# `pptx` is `python-pptx`, not `pptx`. Unknown names are listed for a human to check instead.
# When your tooling starts importing a new library, add one line here.
PIP_NAMES = {"yaml": "PyYAML", "PIL": "pillow", "docx": "python-docx",
             "win32com": "pywin32", "pythoncom": "pywin32", "win32api": "pywin32",
             "win32con": "pywin32", "win32process": "pywin32", "fitz": "PyMuPDF",
             "pptx": "python-pptx", "websocket": "websocket-client",
             "openpyxl": "openpyxl", "comtypes": "comtypes", "pypdf": "pypdf"}
MISSING_RE = re.compile(r"No module named '([\w.]+)'")

# The declaration protocol: a suite prints `[SKIP] <reason>` for EVERY item it could not
# measure. Matched per LINE and anchored to the line start on purpose - any suite may
# print the words "No module named" inside its own toy data (the suite next door really
# does), so only a suite's own declaration counts. Leading whitespace is allowed because a
# suite that prints the marker from inside an indented block, or that forwards a child
# runner's output, is still declaring honestly; the BRACKETS are what stop a false count.
SKIP_RE = re.compile(r"^[ \t]*\[SKIP\][ \t]*(.*)$", re.M)

# One line per assertion, in any of the spellings suites actually use: `[PASS] x`,
# `PASS x`, indented variants, `PASS - x`. A separator character is REQUIRED right after
# the label so that `PASSED`, `PASS*` (a runner label) and a closing `ALL PASS` are not
# counted. FAIL lines count too: a red turn is already blocked at another door, and
# counting them keeps the number from dropping merely because a suite went red.
ASSERTION_RE = re.compile(r"(?m)^[ \t]*(?:\[(?:PASS|FAIL)\]|PASS|FAIL)(?=[ \t·:])")
# The fifth spelling: suites that use bare `assert` and print one roll-up `PASS 10/10`.
# Counting lines would peg them at 1 forever - delete nine scenarios and the number never
# moves. Take the LEFT side (how many actually ran), never the denominator: the denominator
# is a hand-typed constant that does not budge when a case is deleted.
# `\r?` is not decoration: a child process on Windows ends its lines with CRLF, so without
# it the end-of-line branch never matches and every roll-up suite silently counts as one.
ROLLUP_RE = re.compile(
    r"(?m)^[ \t]*(?:PASS|FAIL)[ \t]+(\d+)[ \t]*/[ \t]*\d+(?=[ \t]*(?:·|\r?$))")

# A desktop office application holds its document open hard enough that both `open(rb)`
# and a plain file copy are refused, so merely LOOKING at a spreadsheet turns every suite
# that reads it red. The extension list is deliberately narrow: a PermissionError on a
# `.py` or `.json` is a different animal (filesystem permissions, another process writing)
# and must not borrow a diagnosis that tells people to close an application.
LOCKED_RE = re.compile(
    r"PermissionError:[^\n]*?['\"]([^'\"\n]+\.(?:xlsx|xlsm|xltx|xls|docx|docm|dotx|doc"
    r"|pptx|ppt))['\"]", re.I)


def skips(res: dict) -> list:
    """The items a suite DECLARED it could not measure. Empty = it measured everything."""
    return [s.strip() for s in SKIP_RE.findall(res.get("output") or "")]


def missing_module(res: dict) -> str:
    """The library this interpreter lacks, or "" if that is not what happened.

    Tests are run with `sys.executable` - whichever `python` invoked the gate. That is
    routinely not the interpreter a human would get from PATH, so a suite can be red while
    the code it tests is perfectly healthy. Filed as FAIL, it invites the next session to
    go and "fix" working code.

    Caught from BOTH directions, because a missing library shows up two opposite ways:
      * red   - the suite dies on `ModuleNotFoundError` at import time;
      * FALSE GREEN - the suite catches ImportError, prints `[SKIP]`, exits 0, and the
        runner counts it a pass while nothing was measured. This one is the dangerous
        half: a red suite at least argues back."""
    if not res["ok"]:
        m = MISSING_RE.search(res.get("output") or "")
        if m:
            return m.group(1).split(".")[0]
    for reason in skips(res):            # green, but declared it skipped for want of a lib
        m = MISSING_RE.search(reason)
        if m:
            return m.group(1).split(".")[0]
    return ""


def _still_locked(p: Path) -> bool:
    """Take the measurement AGAIN; do not trust the text in the output.

    Any suite can print the string `PermissionError` inside its own fixtures - the exact
    trap `MISSING_RE` has to dodge by reading only a suite's own declaration. Here there is
    something better than a convention: open the file right now. Still refused, and the
    lock is an observed fact. Opens fine, and that PermissionError came from somewhere this
    label does not cover, so it stays a plain failure."""
    try:
        with open(p, "rb") as f:
            f.read(1)
        return False
    except PermissionError:
        return True
    except OSError:
        return False                     # absent, or a different error: not this case


def locked_file(res: dict) -> str:
    """Path of the held-open document behind a red suite; "" if that is not the cause.

    Memoised onto the result: `classify` is called several times per suite, each call would
    otherwise touch the disk again - and worse, a file closed midway would hand back two
    different verdicts for the same run."""
    if "_locked" in res:
        return res["_locked"]
    res["_locked"] = ""
    if not res.get("ok"):
        home = Path(res["path"]).parent      # suites run with cwd = their own folder
        for m in LOCKED_RE.findall(res.get("output") or ""):
            p = Path(m.replace("\\\\", "\\"))    # the path came out of a repr: undo doubling
            if not p.is_absolute():
                p = home / p
            if _still_locked(p):
                res["_locked"] = str(p)
                break
    return res["_locked"]


def who_holds_it() -> str:
    """A command that names the culprit. PRINTED, never run: a gate has no business
    touching a user's processes, and the reader deserves to see what they were told to do."""
    if os.name == "nt":
        return ('powershell -NoProfile -Command "Get-Process EXCEL,WINWORD,POWERPNT '
                '-ErrorAction SilentlyContinue | Select-Object Id,ProcessName,MainWindowTitle"')
    return "lsof -- <the file named above>"


def classify(res: dict) -> str:
    """One label per suite. FIVE of them, and they must not blur together:
    PASS (measured, green) - PASS* (green, with declared gaps) - MISSING-LIB (measurement
    broken, BLOCKS) - LOCKED-FILE (measurement broken, BLOCKS) - FAIL (code broken, BLOCKS)."""
    if missing_module(res):
        return "MISSING-LIB"
    if locked_file(res):
        return "LOCKED-FILE"
    if not res["ok"]:
        return "FAIL"
    return "PASS*" if skips(res) else "PASS"


def count_assertions(res: dict) -> int:
    """How many assertions the suite ACTUALLY ran - counted from its output, not asked."""
    out = res.get("output") or ""
    rollups = [int(n) for n in ROLLUP_RE.findall(out)]
    # A roll-up line was already counted as 1 above; give that 1 back, add what it declares.
    return len(ASSERTION_RE.findall(out)) - len(rollups) + sum(rollups)


def is_mute(res: dict) -> bool:
    """A MUTE suite: ran, exited 0, and said nothing at all.

    This is precisely where the coverage measurement cannot reach. It catches a count that
    FALLS, and a mute suite sits at 0 forever - nothing to fall from. Delete an entire test
    class out of one and no number moves.

    Both exclusions are deliberate, so this fires only where it is the sole signal:
      * `ok` - red and unmeasurable suites usually die before printing anything; they are
        blocked at another door already, and shouting here would blame the measurement.
      * no `[SKIP]` - a suite that declared its gaps has spoken through the other channel.
        "Not measured yet" is not the same as silent."""
    return bool(res.get("ok")) and not count_assertions(res) and not skips(res)


def is_double_count(res: dict) -> bool:
    """A DOUBLE-COUNTING suite: it prints a `[PASS]` label for every assertion AND a roll-up
    `PASS n/m` that totals those same assertions.

    `count_assertions` adds both, so the suite reports 2n. In the private vault this hid in
    ten suites at once (447 reported, 257 real), and deleting ONE assertion made coverage
    fall by two - the mark was inflated, so the gate guarded a fictional number.

    The runner cannot know whether a roll-up overlaps the labels, so it uses a floor: when the
    labels outside the roll-up are at least the roll-up's left side, the roll-up is almost
    certainly recounting them. A deliberate mix (a few labelled guard cases plus a roll-up for
    bare `assert`s, e.g. 4 labels + `PASS 11/11`) has fewer labels than the left side and is
    left alone.

    Green suites only, for the same reason as `is_mute`: a red one is blocked elsewhere."""
    out = res.get("output") or ""
    rollups = [int(n) for n in ROLLUP_RE.findall(out)]
    if not res.get("ok") or not sum(rollups):
        return False
    return len(ASSERTION_RE.findall(out)) - len(rollups) >= sum(rollups)


# unittest assertions, recognised by method name.
_ASSERT_EQUAL = {"assertEqual", "assertEquals", "assertIs", "assertCountEqual",
                 "assertDictEqual", "assertListEqual", "assertTupleEqual", "assertSetEqual"}
_ASSERT_TRUE = {"assertTrue", "assert_"}
# Constructs that turn a constant into a real check: `try: f() / except X: report(..., True)`
# or `if cond: report(..., True) else: report(..., False)` - the control flow IS the check.
_BRANCHES = tuple(getattr(ast, n) for n in ("Try", "If", "IfExp", "Match", "While", "BoolOp",
                                             "With") if hasattr(ast, n))


def _static_expr(n) -> bool:
    """An expression with no call in it: reading it twice gives the same value. `f() == f()`
    is NOT one - comparing two calls is a determinism check, a real contract."""
    if isinstance(n, (ast.Name, ast.Constant)):
        return True
    if isinstance(n, ast.Attribute):
        return _static_expr(n.value)
    if isinstance(n, ast.Subscript):
        return _static_expr(n.value) and _static_expr(n.slice)
    return False


def _same_expr(a, b) -> bool:
    return _static_expr(a) and ast.dump(a) == ast.dump(b)


def _is_assertion_name(n) -> bool:
    """The first argument is an assertion NAME: a string, an f-string, or `"..." % x`."""
    if isinstance(n, ast.Constant):
        return isinstance(n.value, str)
    if isinstance(n, ast.JoinedStr):
        return True
    return (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod)
            and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str))


def junk_assertions(path) -> list:
    """Parse a suite and return the lines that match a CERTAIN junk-test shape.

    Every other door measures whether a suite ran, spoke, or shrank - none asks whether it
    can catch anything. A review discipline for that exists, but it only binds the agents
    that load it. This layer catches, mechanically, exactly three shapes that cannot mean
    anything, and stops there on purpose - one false alarm and the gate gets switched off:

      - constant assert - `assert True`, `self.assertTrue(1)`: compares nothing;
      - self-comparison - `x == x`, `a.b is a.b`, `assertEqual(x, x)` on a call-free
                          expression: the expected value is the value under test;
      - constant PASS   - `report("name", True)` on a straight-line path: prints `[PASS]`
                          unconditionally. Inside try/if/while/with/and-or it does NOT count,
                          because the control flow is the comparison
                          (`except SystemExit: report(..., True)` is a real test).

    Deliberately left out: `f(x) == f(x)` (determinism), `x != x` (NaN probe), and an
    expectation computed by the function under test through an intermediate variable -
    syntax cannot tell those from real tests. A file that does not parse returns nothing:
    that belongs to the red door."""
    try:
        tree = ast.parse(Path(path).read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError, ValueError):
        return []
    hits = []

    def walk(node, in_branch: bool):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            in_branch = False                    # a function body is a fresh path
        if isinstance(node, ast.Assert) and isinstance(node.test, ast.Constant) \
                and node.test.value:
            hits.append((node.lineno, "constant assert"))
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 \
                and isinstance(node.ops[0], (ast.Eq, ast.Is, ast.GtE, ast.LtE)) \
                and _same_expr(node.left, node.comparators[0]):
            hits.append((node.lineno, "compared with itself"))
        elif isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            a = node.args
            if name in _ASSERT_EQUAL and len(a) >= 2 and _same_expr(a[0], a[1]):
                hits.append((node.lineno, "compared with itself"))
            elif name in _ASSERT_TRUE and a and isinstance(a[0], ast.Constant) and a[0].value:
                hits.append((node.lineno, "constant assert"))
            elif not in_branch and len(a) >= 2 and _is_assertion_name(a[0]) \
                    and isinstance(a[1], ast.Constant) and a[1].value is True:
                hits.append((node.lineno, "constant PASS"))
        child_branch = in_branch or isinstance(node, _BRANCHES) \
            or (isinstance(node, (ast.For, ast.AsyncFor)) and bool(node.orelse))
        for child in ast.iter_child_nodes(node):
            walk(child, child_branch)

    walk(tree, False)
    return ["line %d: %s" % (n, k) for n, k in sorted(set(hits))]


# Without a prefix, `tempfile` names its result `tmp` + 8 random characters. Value: where
# `prefix` sits among the positional arguments, per the stdlib signature.
_TEMP_PREFIX_POS = {"TemporaryDirectory": 1, "mkdtemp": 1, "mkstemp": 1, "NamedTemporaryFile": 5}


def anonymous_temp(path) -> list:
    """Parse one tooling file and return the lines that create an ANONYMOUS temp dir/file.

    A `tmp` + 8-character name points at nobody. And when a child process loses its
    environment (no TEMP/TMP), `gettempdir()` falls back to the current directory - for a
    vault script, that is the vault root. Leftovers then sit in the knowledge base under a
    name nobody can trace. A prefix makes any leftover name its culprit.

    Only calls that are certainly `tempfile`'s count: `tempfile.X(...)` (including
    `import tempfile as t`) or `X(...)` after `from tempfile import X`. A `prefix=` keyword,
    enough positional arguments to reach `prefix`, or `**kwargs` (unreadable) is not flagged."""
    try:
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        # Both call shapes need an import that contains this word; filtering first skips
        # parsing most files.
        if "tempfile" not in source:
            return []
        tree = ast.parse(source)
    except (OSError, SyntaxError, ValueError):
        return []
    modules, names = {"tempfile"}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname for a in node.names if a.name == "tempfile" and a.asname}
        elif isinstance(node, ast.ImportFrom) and node.module == "tempfile":
            names.update({a.asname or a.name: a.name for a in node.names
                          if a.name in _TEMP_PREFIX_POS})
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
                and f.value.id in modules and f.attr in _TEMP_PREFIX_POS:
            func = f.attr
        elif isinstance(f, ast.Name) and f.id in names:
            func = names[f.id]
        else:
            continue
        kw = {k.arg for k in node.keywords}
        if "prefix" in kw or None in kw or len(node.args) > _TEMP_PREFIX_POS[func]:
            continue
        hits.append((node.lineno, func))
    return ["line %d: %s() without a prefix" % (n, fn) for n, fn in sorted(set(hits))]


def coverage_delta(old: dict, new: dict, on_disk) -> tuple:
    """Compare against the last green mark. Returns (dropped, vanished).

    * dropped  - the suite is still there but ran fewer assertions: a silent skip, or
      cases deleted.
    * vanished - the whole SUITE is gone from disk. Deleting a test file is a coverage
      loss too, and the blindest kind: no suite, no output, nothing to inspect. Only
      suites that once measured something (>0) count, so a suite that was always silent
      does not shout when it is finally cleaned up.

    There is deliberately NO tolerance threshold. A tolerance is exactly the room in which
    a couple of cases go missing per round, and a couple of cases per round is how coverage
    actually erodes."""
    dropped = [(t, old[t], new[t]) for t in sorted(new)
               if isinstance(old.get(t), int) and new[t] < old[t]]
    vanished = sorted(t for t, n in old.items()
                      if isinstance(n, int) and n > 0 and t not in on_disk)
    return dropped, vanished


def install_command(mods, indent: str = "   ") -> str:
    """Patch the interpreter that is ACTUALLY running the tests - not some other python.

    Only packages known in PIP_NAMES go into the pip line. Any other name gets its own line
    asking for a manual check; `indent` prefixes that second line because callers indent
    only the first."""
    mods = {m for m in mods if m}
    pkgs = sorted({PIP_NAMES[m] for m in mods if m in PIP_NAMES})
    unknown = sorted(m for m in mods if m not in PIP_NAMES)
    lines = []
    if pkgs:
        lines.append('"%s" -m pip install %s' % (sys.executable, " ".join(pkgs)))
    if unknown:
        lines.append("Not a known PyPI package (internal module, another app's, or a broken"
                     " import) - do NOT pip install it by name, check by hand: %s"
                     % ", ".join(unknown))
    return ("\n" + indent).join(lines)


# ---------------------------------------------------------------------------- lock

def _busy_lock(path: Path):
    """Only ONE runner at a time on this machine. Not cosmetic: a suite that mutates real
    documents and restores them will have its restore clobbered by a parallel run. If the
    lock is held, SKIP this round instead of queueing - the green marker stays unwritten,
    so the next turn simply tries again."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        lf = open(str(path) + ".lock", "a+")
    except OSError:
        return None, True                        # cannot lock -> run anyway, never block work
    try:
        if os.name == "nt":
            import msvcrt
            lf.seek(0)
            for _ in range(100):
                try:
                    msvcrt.locking(lf.fileno(), msvcrt.LK_NBLCK, 1)
                    return lf, True
                except OSError:
                    time.sleep(0.01)
            lf.close()
            return None, False
        import fcntl
        try:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lf, True
        except OSError:
            lf.close()
            return None, False
    except Exception:                            # noqa: BLE001
        return lf, True


def _unlock(lf) -> None:
    if not lf:
        return
    try:
        if os.name == "nt":
            import msvcrt
            lf.seek(0)
            msvcrt.locking(lf.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
    except Exception:                            # noqa: BLE001
        pass
    try:
        lf.close()
    except OSError:
        pass


# --------------------------------------------------------------------------- running

def run_one(test: Path, timeout: int) -> dict:
    t0 = time.perf_counter()
    # Make the INSTRUMENT deterministic before trusting its numbers. Output is decoded as
    # UTF-8 below, but a child process inherits the platform's locale encoding for stdout -
    # so a separator character comes back mangled, a counting pattern misses, and the same
    # suite scores differently depending on which shell launched the runner. A suite that
    # only passes on one operator's machine has not been measured.
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        # -B: do not litter the vault with __pycache__ nobody will ever clean up.
        r = subprocess.run([sys.executable, "-B", str(test)], capture_output=True,
                           cwd=str(test.parent), timeout=timeout, env=env)
        out = (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
        code = r.returncode
    except subprocess.TimeoutExpired:
        out, code = "exceeded %ds - counted as FAILED" % timeout, 124
    except OSError as e:
        out, code = "could not run: %r" % (e,), 125
    return {"test": test.name, "path": str(test), "ok": code == 0, "code": code,
            "seconds": round(time.perf_counter() - t0, 1), "output": out}


EXCLUSIVE_RE = re.compile(r"(?mi)^[ \t]*#[ \t]*selfcheck:[ \t]*exclusive\b")


def must_run_alone(test: Path) -> bool:
    """A suite that declares `# selfcheck: exclusive` mutates real vault documents and
    restores them; anything reading the vault meanwhile sees the broken state and goes red
    for no fault of its own. A source that cannot be read is treated as exclusive: when in
    doubt, be slow and right."""
    try:
        return bool(EXCLUSIVE_RE.search(test.read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return True


def default_jobs() -> int:
    """Serial unless asked. Parallel is only safe for suites that keep to their own temp
    directory, and that is the operator's knowledge, not something to assume."""
    env = (os.environ.get("KB_TOOLING_JOBS") or "").strip()
    return int(env) if env.isdigit() and int(env) > 0 else 1


def run_all(vault: Path, timeout: int, quiet: bool = False, jobs: int = 1):
    """Run every discovered suite. Returns (results, the suites that were on disk).

    The suite list is returned as well as the results because a suite that VANISHED can
    only be noticed by comparing what is on disk against the last green mark - and a
    deleted file produces no result to inspect.

    `jobs` > 1: suites that do not declare themselves exclusive run in parallel first; a
    suite that is red there is re-run alone, and the exclusive ones run alone last. Measured
    on the vault this was built for: 66 suites, about 910 s serial, about 172 s at 6 jobs,
    the same assertion count for every suite."""
    tests = discover(vault)
    pool = [t for t in tests if not must_run_alone(t)] if jobs > 1 else []
    if len(pool) < 2:
        pool = []
    alone = [t for t in tests if t not in pool]
    if pool and not quiet:
        print("%d suites in parallel (%d jobs), %d alone"
              % (len(pool), min(jobs, len(pool)), len(alone)))

    def rounds():
        again = []
        if pool:
            with ThreadPoolExecutor(max_workers=min(jobs, len(pool))) as ex:
                for t, res in zip(pool, ex.map(lambda t: run_one(t, timeout), pool)):
                    # Red while sharing the machine is not yet evidence about the code.
                    # The run with authority is the one where the suite had it to itself.
                    if classify(res) == "FAIL":
                        again.append((t, res))
                    else:
                        yield res
        for t, first in again:
            if not quiet:
                tail = (first["output"].strip().splitlines() or [""])[-1]
                print("~ RE-RUN ALONE %s - red in the parallel phase (%s)" % (t.name, tail[:160]))
            yield run_one(t, timeout)
        for t in alone:
            yield run_one(t, timeout)

    results = []
    for res in rounds():
        results.append(res)
        if not quiet:
            # Print the assertion count on every line. It is the number the next run
            # compares against, so showing it each time lets a reader watch coverage
            # move before the gate ever has to shout about it.
            print("%-11s %-28s (%.1fs)  %d assertions  %s"
                  % (classify(res), res["test"], res["seconds"],
                     count_assertions(res), res["path"]))
            for reason in skips(res):            # declared gaps must be VISIBLE
                print("      ~ skipped: %s" % reason)
            if not res["ok"]:
                for line in res["output"].strip().splitlines()[-12:]:
                    print("      | " + line)
    return results, tests


def cmd_run(args, vault: Path, details=None) -> int:
    sp = state_path(vault, args.state)
    if args.if_stale:
        need, why = stale(vault, sp)
        if not need:
            if not args.json:
                print("Skipped: %s." % why)
            return 0
        if not args.json:
            print("Running because %s" % why)

    lf, got = _busy_lock(sp)
    if not got:
        if (getattr(args, "reason", "") or "").strip():
            # Skipping a `run` is harmless (the next one catches up). Skipping an `accept`
            # with exit 0 reads as "accepted" to the caller while nothing was written.
            print("NOT ACCEPTED: another runner is active on this machine - nothing was"
                  " written. Re-run `accept` when it finishes.", file=sys.stderr)
            return 2
        if not args.json:
            print("Skipping this round: another runner is active on this machine.")
        return 0
    try:
        t0 = time.perf_counter()
        # Read the mark BEFORE running: save_state below overwrites it, and the old
        # numbers are exactly what this run has to be compared against.
        st_old = load_state(sp)
        mark_old = st_old.get("counts") if isinstance(st_old.get("counts"), dict) else {}
        reason = (getattr(args, "reason", "") or "").strip()
        results, tests = run_all(vault, args.timeout, quiet=args.json,
                                 jobs=getattr(args, "jobs", 0) or default_jobs())
        # Broken code and broken measurement both BLOCK - but they get separate names,
        # because the repair for one is the opposite of the repair for the other.
        no_lib = [r for r in results if classify(r) == "MISSING-LIB"]
        locked = [r for r in results if classify(r) == "LOCKED-FILE"]
        bad = [r for r in results if classify(r) == "FAIL"]
        mods = sorted({missing_module(r) for r in no_lib})
        # Green, but with declared gaps: NOT blocked (the reason may be unfixable on this
        # machine), yet never allowed to go invisible either.
        partial = [r for r in results if classify(r) == "PASS*"]
        skipped_items = sum(len(skips(r)) for r in results)
        # Coverage is only compared when the run is otherwise clean: a red suite usually
        # dies early and prints fewer assertions, and comparing that would report a "drop"
        # whose real culprit is the failure already blocked at another door.
        counts = {r["test"]: count_assertions(r) for r in results}
        clean = not bad and not no_lib and not locked
        dropped, vanished = (coverage_delta(mark_old, counts, {t.name for t in tests})
                             if clean else ([], []))
        mute = [r["test"] for r in results if is_mute(r)]
        # A double-counting suite blocks exactly like a mute one (same doors, and the same
        # refusal to go through `accept`): both are a broken measurement, not coverage that
        # fell for a reason.
        double = [r["test"] for r in results if is_double_count(r)]
        # Junk assertions block at the same door: an assertion that cannot fail adds a fake
        # number to coverage, and accepting it would lock that number into the mark.
        junk = {r["test"]: junk_assertions(r["path"]) for r in results}
        junk = {t: hits for t, hits in junk.items() if hits}
        # Anonymous temp dirs: scan EVERY tooling file, not only the suites that ran - the
        # culprit is usually a tool, not a test.
        anon = {}
        for p in walk_attachments(vault):
            hits = anonymous_temp(p)
            if hits:
                anon[p.relative_to(vault).as_posix()] = hits
        miscounted = mute + double + sorted(junk) + sorted(anon)
        accepted_ok = False                      # True only once read back from disk
        if details is not None:
            # So the Stop hook can name the actual cause instead of saying "something is
            # red" - the four causes have four different repairs.
            details.clear()
            details.update({"failed": [r["test"] for r in bad],
                            "missing_lib": [r["test"] for r in no_lib],
                            "missing_modules": mods,
                            "locked": [r["test"] for r in locked],
                            "locked_files": sorted({locked_file(r) for r in locked}),
                            "coverage_dropped": [t for t, _a, _b in dropped],
                            "vanished": list(vanished), "mute": list(mute),
                            "double_count": list(double), "junk": dict(junk),
                            "anonymous_temp": dict(anon)})

        # `vanished` has to survive this door: a vault whose suites were all deleted also
        # lands in "no suites found", and returning 0 here is silence at the exact moment
        # the gate should be loudest.
        if not results and not vanished:
            if not args.json:
                print("No suites found (%s/**/attachments/test_*.py)." % vault.name)
            save_state(sp, {"last_ok": time.time(), "host": HOST, "tests": 0,
                            "runtime": runtime_fingerprint(),
                            "signature": signature(vault, st_old.get("signature"))})
            return 0
        if clean and not miscounted and (not (dropped or vanished) or reason):
            mark = {"last_ok": time.time(), "host": HOST, "tests": len(results),
                    "skipped": skipped_items, "counts": counts,
                    "runtime": runtime_fingerprint(),
                    "signature": signature(vault, st_old.get("signature"))}
            if reason and (dropped or vanished):
                # Lowering the mark is a deliberate act and must leave a trace: a mark that
                # fell for a forgotten reason is indistinguishable next time from one that
                # fell because something slipped through.
                history = [x for x in (st_old.get("accepted") or []) if isinstance(x, dict)]
                history.append({"when": time.strftime("%Y-%m-%d %H:%M"), "reason": reason,
                                "dropped": [{"test": t, "was": a, "now": b}
                                            for t, a, b in dropped],
                                "vanished": list(vanished)})
                mark["accepted"] = history[-5:]
            elif st_old.get("accepted"):
                mark["accepted"] = st_old["accepted"]
            saved = save_state(sp, mark)
            if reason and (dropped or vanished):
                accepted_ok = saved and read_back_acceptance(sp, mark)

        if no_lib and not args.json:
            print("\n" + "=" * 72, file=sys.stderr)
            print("BROKEN MEASUREMENT, NOT BROKEN CODE - %d suite(s) red for want of a"
                  " library:" % len(no_lib), file=sys.stderr)
            for r in no_lib:
                print("   - %s <- needs `%s`" % (r["test"], missing_module(r)), file=sys.stderr)
            print("   Interpreter running the tests: %s" % sys.executable, file=sys.stderr)
            print("   Do NOT edit the code. Patch that exact interpreter:", file=sys.stderr)
            print("   %s" % install_command(mods), file=sys.stderr)
            print("=" * 72, file=sys.stderr)
        if locked and not args.json:
            print("\n" + "=" * 72, file=sys.stderr)
            print("BROKEN MEASUREMENT, NOT BROKEN CODE - %d suite(s) red because a document"
                  " is HELD OPEN:" % len(locked), file=sys.stderr)
            for r in locked:
                print("   - %s <- %s" % (r["test"], Path(locked_file(r)).name), file=sys.stderr)
            print("   RE-CHECKED just now: the file still refuses to open for reading.",
                  file=sys.stderr)
            print("   Desktop office applications lock hard - reading and copying are both",
                  file=sys.stderr)
            print("   refused, so there is no way around this in code. Close it and re-run;",
                  file=sys.stderr)
            print("   to find the holder:", file=sys.stderr)
            print("   %s" % who_holds_it(), file=sys.stderr)
            print("=" * 72, file=sys.stderr)
        if partial and not args.json:
            print("\n~ NOT FULLY MEASURED (not blocking): %d item(s) skipped across %d green"
                  " suite(s) -" % (skipped_items, len(partial)))
            for r in partial:
                for why_skip in skips(r):
                    print("   - %s: %s" % (r["test"], why_skip))
            print("  'green' here means the REST is green, not that everything was measured.")
        if (dropped or vanished) and not args.json:
            print("\n" + "=" * 72, file=sys.stderr)
            if reason and accepted_ok:
                print("COVERAGE FELL - ACCEPTED: %s" % reason, file=sys.stderr)
            elif reason:
                print("COVERAGE FELL - NOT ACCEPTED: %s" % reason, file=sys.stderr)
            else:
                print("COVERAGE FELL - every suite is green, but they measured LESS than at"
                      " the last green run:", file=sys.stderr)
            for t, a, b in dropped:
                print("   - %s: %d -> %d assertions (lost %d)" % (t, a, b, a - b),
                      file=sys.stderr)
            for t in vanished:
                print("   - %s: the whole SUITE is gone from disk (last mark: %d assertions)"
                      % (t, mark_old.get(t, 0)), file=sys.stderr)
            if reason and accepted_ok:
                print("   Record read back from: %s" % sp, file=sys.stderr)
                print("   Interpreter: %s - every other interpreter on this machine keeps its"
                      " own mark and must accept separately." % sys.executable,
                      file=sys.stderr)
            elif reason and clean and not miscounted:
                print("   COULD NOT SAVE the record (write failed or read-back mismatch): %s"
                      % sp, file=sys.stderr)
                print("   The old mark still stands - the next run blocks again. Check that"
                      " file is writable and re-run.", file=sys.stderr)
            elif reason:
                print("   This run was not clean, so NOTHING was written - fix the red/mute"
                      " suite and re-run `accept`.", file=sys.stderr)
            if not reason:
                print("   Green while measuring less = a silent skip, or assertions deleted."
                      " There is no", file=sys.stderr)
                print("   [SKIP] line to read, so this number is the ONLY signal - do not"
                      " wave it through.", file=sys.stderr)
                print("   Restore the coverage, or lower the mark ON THE RECORD:",
                      file=sys.stderr)
                print('   python "%s" accept --reason "..."' % __file__, file=sys.stderr)
            print("=" * 72, file=sys.stderr)
        if mute and not args.json:
            print("\n" + "=" * 72, file=sys.stderr)
            print("MUTE SUITE(S) - %d ran, exited 0, and asserted nothing:" % len(mute),
                  file=sys.stderr)
            for t in mute:
                print("   - %s" % t, file=sys.stderr)
            print("   The coverage measurement cannot reach these: their count is 0, and 0"
                  " cannot fall -", file=sys.stderr)
            print("   an entire test class could be deleted without moving a number. That is"
                  " a hole in the", file=sys.stderr)
            print("   net itself, so it is refused at the door rather than discovered after"
                  " the loss.", file=sys.stderr)
            print("   Fix: print ONE line per assertion - `[PASS] <name>` / `[FAIL] <name>`."
                  " Deliberate", file=sys.stderr)
            print("   gaps get `[SKIP] <reason>` - once declared, a suite is no longer mute.",
                  file=sys.stderr)
            print("=" * 72, file=sys.stderr)
        if double and not args.json:
            print("\n" + "=" * 72, file=sys.stderr)
            print("DOUBLE-COUNTING SUITE(S) - %d print a `[PASS]` label per assertion AND a"
                  " roll-up `PASS n/m`:" % len(double), file=sys.stderr)
            for t in double:
                print("   - %s" % t, file=sys.stderr)
            print("   The gate adds both, so the coverage mark is twice the real number and"
                  " deleting one", file=sys.stderr)
            print("   assertion makes it fall by two. Fix: drop the roll-up, keep the labels;"
                  " print any", file=sys.stderr)
            print("   summary in other words, e.g. `Total: n assertions green`.",
                  file=sys.stderr)
            print("=" * 72, file=sys.stderr)
        if junk and not args.json:
            print("\n" + "=" * 72, file=sys.stderr)
            print("JUNK ASSERTIONS - %d suite(s) contain assertions that cannot fail:"
                  % len(junk), file=sys.stderr)
            for t in sorted(junk):
                for hit in junk[t]:
                    print("   - %s %s" % (t, hit), file=sys.stderr)
            print("   A constant assert, a value compared with itself, or `report(name, True)`"
                  " on a straight", file=sys.stderr)
            print("   path still prints [PASS] and counts as coverage, but catches nothing."
                  " Compare against an", file=sys.stderr)
            print("   independent expected value, or delete it. `accept` is no way out.",
                  file=sys.stderr)
            print("=" * 72, file=sys.stderr)
        if anon and not args.json:
            print("\n" + "=" * 72, file=sys.stderr)
            print("ANONYMOUS TEMP DIRS - %d tooling file(s) create a temp dir/file with no"
                  " prefix:" % len(anon), file=sys.stderr)
            for t in sorted(anon):
                for hit in anon[t]:
                    print("   - %s %s" % (t, hit), file=sys.stderr)
            print("   A `tmp` + 8-character name points at nobody, and without TEMP/TMP it"
                  " lands in the", file=sys.stderr)
            print("   vault root. Fix: pass `prefix=\"<tool-name>-\"`. `accept` is no way out.",
                  file=sys.stderr)
            print("=" * 72, file=sys.stderr)

        if args.json:
            print(json.dumps({"ok": clean and not miscounted
                              and (not (dropped or vanished) or accepted_ok),
                              "seconds": round(time.perf_counter() - t0, 1),
                              "missing_libs": mods,
                              "locked_files": {r["test"]: locked_file(r) for r in locked},
                              "skipped": {r["test"]: skips(r) for r in results if skips(r)},
                              "assertions": counts,
                              "coverage_dropped": [{"test": t, "was": a, "now": b}
                                                   for t, a, b in dropped],
                              "vanished": list(vanished), "mute": mute,
                              "double_count": double, "junk": junk,
                              "anonymous_temp": anon,
                              "results": [{k: v for k, v in r.items() if k != "output"}
                                          for r in results]}, ensure_ascii=False, indent=1))
        else:
            print("\nRESULT (%.1fs): %s%s%s" % (
                time.perf_counter() - t0,
                "ALL PASS, %d suites" % len(results) if clean
                else "FAILED %d/%d - %s" % (len(bad), len(results),
                                            ", ".join(r["test"] for r in bad)) if bad
                else "%d/%d suites could not be measured" % (len(no_lib) + len(locked),
                                                             len(results)),
                ("" if not mods else
                 " - MISSING LIBRARY %s (broken measurement, not broken code)"
                 % ", ".join(mods))
                + ("" if not locked else
                   " - DOCUMENT HELD OPEN: %s (broken measurement, not broken code)"
                   % ", ".join(sorted({Path(locked_file(r)).name for r in locked}))),
                ("" if not skipped_items else " - %d item(s) skipped" % skipped_items)
                + (" - %d assertions" % sum(counts.values()))
                + ("" if not (dropped or vanished) else
                   " - COVERAGE FELL in %d suite(s)" % (len(dropped) + len(vanished)))
                + ("" if not mute else " - %d MUTE" % len(mute))
                + ("" if not double else " - %d DOUBLE-COUNTED" % len(double))
                + ("" if not junk else " - %d JUNK" % len(junk))
                + ("" if not anon else " - %d ANONYMOUS TEMP" % len(anon))))

        # Coverage loss BLOCKS, like a red suite. Reporting without blocking would rebuild
        # the very silent channel this measurement exists to close: on the Stop-hook path,
        # exit 0 means nobody reads a single line of the above. The way out is `accept
        # --reason`, not switching the gate off - lowering the mark is fine, lowering it
        # quietly is not.
        #
        # A MUTE suite blocks too, and deliberately gets NO acceptance path. The two are
        # different admissions: lowering a mark says coverage fell for a reason, while
        # silence says the instrument never reached that suite at all - "accepting" that
        # is agreeing to let it drift forever. The fix costs one print statement.
        #
        # "Accepted" means the record READ BACK from disk, not that --reason was passed. A
        # failed write on an otherwise clean run exits 2 (environment), apart from 1 (red).
        if reason and not args.json and not (dropped or vanished) and clean \
                and not miscounted:
            print("\nNOTHING TO ACCEPT: coverage did not fall against the mark at %s - no"
                  " acceptance record written.\n   Interpreter: %s. If another gate still"
                  " blocks, it is reading a different mark file (other interpreter/machine)."
                  % (sp, sys.executable))
        if reason and not args.json and not clean:
            print("\nNOT ACCEPTED: this run was not clean (red / missing library / held"
                  " document) - nothing was written.", file=sys.stderr)
        coverage_blocks = bool(dropped or vanished) and not accepted_ok
        if coverage_blocks and reason and clean and not miscounted:
            return 2
        return 1 if (bad or no_lib or locked or coverage_blocks or miscounted) else 0
    finally:
        _unlock(lf)


def cmd_list(args, vault: Path) -> int:
    tests = discover(vault)
    missing = tools_without_test(vault)
    if args.json:
        print(json.dumps({"tests": [str(t.relative_to(vault)).replace("\\", "/") for t in tests],
                          "tools_without_test": missing}, ensure_ascii=False, indent=1))
        return 0
    print("Suites discovered (%d):" % len(tests))
    for t in tests:
        print("  - %s" % str(t.relative_to(vault)).replace("\\", "/"))
    scope = "/".join(TOOLING_ROOTS) if TOOLING_ROOTS else "the whole vault"
    print("\nTools under %s with no test beside them (%d) - informational, NOT a failure:"
          % (scope, len(missing)))
    for m in missing:
        print("  - %s" % m)
    need, why = stale(vault, state_path(vault, args.state))
    print("\nGreen marker: %s (%s)" % ("needs a run" if need else "still valid", why))
    return 0


def cmd_forget(args, vault: Path) -> int:
    sp = state_path(vault, args.state)
    try:
        sp.unlink()
        print("Dropped the green marker: %s" % sp)
    except OSError:
        print("No green marker to drop (%s)." % sp)
    return 0


def read_payload() -> dict:
    """Read bytes and decode UTF-8 explicitly: a child process on Windows inherits a
    locale stdin encoding, so text mode mangles non-ASCII paths in the payload."""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    except Exception:                            # noqa: BLE001
        return {}
    try:
        d = json.loads(raw or "{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def cmd_hook_stop(args) -> int:
    """Stop hook: block the turn from ending when tooling just changed and a suite is red."""
    if gate_off():
        return 0
    d = read_payload()
    vault = Path(args.vault) if args.vault else find_vault(Path(d.get("cwd") or os.getcwd()))
    if not vault:
        vault = find_vault(Path(__file__).resolve())
    if not vault:
        return 0
    sp = state_path(vault, args.state)
    need, why = stale(vault, sp)
    if not need:
        return 0                                 # the quiet path: ~0.2s per turn

    ns = argparse.Namespace(state=args.state, if_stale=False, json=False,
                            timeout=args.timeout, reason="")
    details = {}
    if cmd_run(ns, vault, details) == 0:
        return 0
    again = bool(d.get("stop_hook_active"))
    # Name the cause. "A suite is red" sent at a locked document, or at coverage that
    # quietly fell, is how people end up editing code that was never broken.
    if details.get("mute"):
        headline = "a tooling suite ran green while asserting NOTHING (%s)" \
                   % ", ".join(details["mute"][:3])
        repair = "Print one line per assertion, or declare the gap with [SKIP]."
    elif details.get("double_count"):
        headline = "a tooling suite counts its assertions TWICE - labels plus a roll-up (%s)" \
                   % ", ".join(details["double_count"][:3])
        repair = "Drop the `PASS n/m` roll-up and keep one `[PASS]` label per assertion."
    elif details.get("junk"):
        headline = "a tooling suite has assertions that CANNOT FAIL (%s)" % "; ".join(
            "%s %s" % (t, h) for t in sorted(details["junk"]) for h in details["junk"][t][:3])
        repair = "Compare against an independent expected value, or delete the assertion."
    elif details.get("anonymous_temp"):
        headline = "a tooling file creates an ANONYMOUS temp dir (%s)" % "; ".join(
            "%s %s" % (t, h) for t in sorted(details["anonymous_temp"])
            for h in details["anonymous_temp"][t][:3])
        repair = 'Pass prefix="<tool-name>-" so any leftover names its culprit.'
    elif details.get("coverage_dropped") or details.get("vanished"):
        headline = "tooling test COVERAGE fell since the last green run"
        repair = 'Restore it, or lower the mark on the record: accept --reason "..."'
    elif details.get("locked"):
        headline = "a tooling suite could not be MEASURED - a document is held open (%s)" \
                   % ", ".join(Path(p).name for p in details["locked_files"][:3])
        repair = "Close that document and re-run. The code is not the problem."
    elif details.get("missing_lib"):
        headline = "a tooling suite could not be MEASURED - this interpreter lacks %s" \
                   % ", ".join(details["missing_modules"][:3])
        repair = "Patch the interpreter shown above. Do NOT edit the code."
    else:
        headline = "a tooling test suite is RED"
        repair = "Fix it before stopping - or say explicitly that you are leaving it red."
    print("\n".join([
        "",
        "TOOLING GATE: %s, after %s." % (headline, why),
        repair,
        'Re-run: python "%s" run' % __file__,
        "(emergency: KB_TOOLING_GATE_OFF=1 disables this gate)",
    ]), file=sys.stderr)
    if again:
        print("Already blocked once this turn - allowing the stop so nothing gets trapped.",
              file=sys.stderr)
        return 0
    return 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Gate that runs the tests guarding vault tooling.")
    ap.add_argument("cmd", choices=["run", "list", "hook-stop", "accept", "forget"])
    ap.add_argument("--if-stale", action="store_true",
                    help="run: only when a tooling file changed since the last green run")
    ap.add_argument("--reason", default="",
                    help="accept: why the coverage mark is being lowered (required)")
    ap.add_argument("--vault", default="", help="vault root (default: nearest marker dir)")
    ap.add_argument("--state", default="", help="green-marker file (default: per-machine cache)")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds per suite")
    ap.add_argument("--jobs", type=int, default=0,
                    help="suites to run at a time (default 1, or KB_TOOLING_JOBS); suites"
                         " declaring `# selfcheck: exclusive` always run alone")
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "hook-stop":
        try:
            return cmd_hook_stop(args)
        except Exception as e:                   # noqa: BLE001 - fail open, never trap a session
            print("tooling_selfcheck hook error (allowing): %r" % (e,), file=sys.stderr)
            return 0

    # --vault is VALIDATED, not merely accepted: a typo would find no suites, report green
    # and write a green marker - after which the gate stays silent forever. A gate whose
    # failure mode is "quietly reassuring" is worse than no gate.
    vault = Path(args.vault).resolve() if args.vault else find_vault(Path(__file__).resolve())
    if not is_vault(vault):
        print("error: %s is not a vault root (looked for %s) - check --vault"
              % (vault or Path(__file__).parent, ", ".join(ROOT_MARKERS)), file=sys.stderr)
        return 2
    if args.cmd == "run":
        return cmd_run(args, vault)
    if args.cmd == "accept":
        # An acceptance with no stated reason is exactly the quiet lowering this exists to
        # prevent, so the empty case is refused rather than defaulted.
        if not args.reason.strip():
            print("error: accept requires --reason \"why coverage is allowed to fall\"",
                  file=sys.stderr)
            return 2
        return cmd_run(args, vault)
    if args.cmd == "list":
        return cmd_list(args, vault)
    return cmd_forget(args, vault)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
