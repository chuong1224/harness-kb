# -*- coding: utf-8 -*-
"""
test_tooling_selfcheck.py - break-the-gate tests for tooling_selfcheck.py.

A gate that is always green is worse than no gate: it manufactures confidence. These
cases build a throwaway vault in the system temp directory with toy suites of every kind
- passing, failing, hanging - and demand the runner react correctly: discover, catch red,
respect the green marker, and block (or refrain from blocking) at exactly the right
moments. Every command is given an explicit --vault under temp; all but the namespace
regression also use an explicit --state. The default-state cases redirect LOCALAPPDATA
under the same temp root, so a real vault and its marker are never touched.

Run:   python examples/scripts/test_tooling_selfcheck.py
Exit:  0 = all cases pass, 1 = at least one failed
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SCRIPT = Path(__file__).resolve().parent / "tooling_selfcheck.py"
TMP_PREFIX = "toolgate-test-"
failures = 0
vault = None
state = None
temp_root = None

TEST_OK = "import pathlib\n" \
          "p = pathlib.Path(__file__).with_name('runs.txt')\n" \
          "p.write_text(str(int(p.read_text()) + 1) if p.exists() else '1')\n" \
          "print('toy suite ok')\n" \
          "print('[PASS] toy assertion one')\n" \
          "print('[PASS] toy assertion two')\n"
TEST_RED = "print('toy suite red')\nraise SystemExit(1)\n"
TEST_SLOW = "import time\ntime.sleep(9)\n"

# One assertion instead of two: the shape of a silent skip, or of deleted cases.
TEST_THIN = "print('[PASS] toy assertion one')\n"
# Green, exits 0, asserts nothing, declares nothing - the suite the coverage count cannot
# see, because 0 cannot fall.
TEST_MUTE = "print('did some work')\n"
# Declares its gaps in full: not measured, but not silent either.
TEST_SKIPPED = "print('[SKIP] needs a browser that is not installed here')\n"
# A bare-assert suite reporting one roll-up line. Counting lines would peg it at 1.
# Deliberately ASCII: a toy suite printing a non-ASCII separator would die on a console
# whose redirected encoding is not UTF-8, and that failure would look like a gate bug.
TEST_ROLLUP = "print('PASS 7/7')\n"
# The interpreter genuinely lacks this module.
TEST_NOLIB = "import definitely_not_installed_xyz\nprint('[PASS] never reached')\n"
# The dangerous half: catches the ImportError, declares a skip, exits 0.
TEST_NOLIB_SKIP = "try:\n" \
                  "    import definitely_not_installed_xyz\n" \
                  "except ImportError:\n" \
                  "    print(\"[SKIP] No module named 'definitely_not_installed_xyz'\")\n"
# Red while PRINTING a lock error about a document that is not locked at all: the label
# must not be handed out on the strength of the text.
TEST_FAKE_LOCK = "print('[PASS] one')\n" \
                 'print("PermissionError: [Errno 13] Permission denied: \'ledger.xlsx\'")\n' \
                 "raise SystemExit(1)\n"
# A real permission error, on a file the diagnosis does not cover.
TEST_LOCK_OTHER = "print('[PASS] one')\n" \
                  'print("PermissionError: [Errno 13] Permission denied: \'config.json\'")\n' \
                  "raise SystemExit(1)\n"
# GREEN, and mentions the string in its own toy data. Must stay a pass.
TEST_GREEN_MENTIONS = "print('[PASS] handles the message')\n" \
                      'print("sample: PermissionError: [Errno 13] denied: \'book.xlsx\'")\n'


def report(name, ok, detail=""):
    global failures
    if not ok:
        failures += 1
    print("[%s] %s" % ("PASS" if ok else "FAIL", name))
    if not ok and detail:
        print("---- output ----\n" + detail.strip() + "\n----------------")


def own_temp(p):
    """Accept only paths owned by this exact test run; every deletion goes through here."""
    if p is None or temp_root is None:
        return False
    try:
        candidate = Path(p).resolve()
        owner = temp_root.resolve()
        system_temp = Path(tempfile.gettempdir()).resolve()
    except OSError:
        return False
    owner_is_safe = (
        owner != system_temp
        and system_temp in owner.parents
        and owner.name.startswith(TMP_PREFIX)
    )
    return owner_is_safe and (candidate == owner or owner in candidate.parents)


def wipe(p):
    """Delete only directories owned by this test run; reject everything else."""
    if own_temp(p):
        shutil.rmtree(p, ignore_errors=True)


def run(argv, stdin=None, env_extra=None):
    env = dict(os.environ)
    for k in ("KB_TOOLING_GATE_OFF", "KB_TOOLING_STATE", "KB_TOOLING_TIMEOUT",
              "KB_TOOLING_JOBS"):
        env.pop(k, None)
    env["KB_TOOLING_ROOTS"] = "Ops"
    env.update(env_extra or {})
    p = subprocess.run([sys.executable, "-B", str(SCRIPT)] + argv,
                       input=(stdin or "").encode("utf-8") if stdin is not None else None,
                       capture_output=True, cwd=str(vault), env=env, timeout=120)
    dec = lambda b: (b or b"").decode("utf-8", "replace")   # noqa: E731
    return p.returncode, dec(p.stdout) + dec(p.stderr)


def att(folder="Gate Demo") -> Path:
    p = vault / "Ops" / folder / "attachments"
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_test(name, body, folder="Gate Demo"):
    att(folder).joinpath(name).write_text(body, encoding="utf-8")


def runs_count(folder="Gate Demo") -> int:
    p = att(folder) / "runs.txt"
    return int(p.read_text()) if p.is_file() else 0


def stop_payload(active=False) -> str:
    return json.dumps({"session_id": "s1", "hook_event_name": "Stop", "cwd": str(vault),
                       "stop_hook_active": active})


def base(*extra):
    return ["--vault", str(vault), "--state", str(state)] + list(extra)


def reset():
    """Start a block from zero: no suites on disk, no green marker."""
    wipe(att())
    att().mkdir(parents=True, exist_ok=True)
    try:
        state.unlink()
    except OSError:
        pass


def mark() -> dict:
    try:
        return json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def hold_file(path: Path):
    """Hold `path` so that opening it for READING is refused, the way a desktop office
    application holds its document. Returns a release callable, or None when this platform
    (or this user) cannot produce that state - in which case the caller declares a [SKIP]
    rather than pretending the case ran."""
    if os.name == "nt":
        import ctypes
        handle = ctypes.windll.kernel32.CreateFileW(
            str(path), 0x80000000, 0, None, 3, 0x80, None)   # GENERIC_READ, share=0
        if handle in (0, -1, 2 ** 64 - 1):
            return None
        return lambda: ctypes.windll.kernel32.CloseHandle(handle)
    # POSIX has no mandatory locking; mode 0 is the portable way to make open() refuse -
    # except for root, who ignores it, so the effect is verified before being relied on.
    try:
        original = path.stat().st_mode
        os.chmod(str(path), 0)
        with open(str(path), "rb"):
            pass
    except PermissionError:
        return lambda: os.chmod(str(path), original)
    except OSError:
        return None
    os.chmod(str(path), original)                 # it opened anyway: no lock to be had
    return None


def main() -> int:
    global vault, state, temp_root
    tmp = Path(tempfile.mkdtemp(prefix=TMP_PREFIX))
    temp_root = tmp.resolve()
    vault = tmp / "demo vault"                    # a space in the path, on purpose
    (vault / ".obsidian").mkdir(parents=True)
    state = tmp / "cache" / "green-marker.json"
    try:
        # Destructive-delete fuse: inspect paths only; never delete the unsafe examples.
        report("S1. own_temp rejects the current directory",
               not own_temp(Path()) and not own_temp(Path.cwd()))
        report("S2. own_temp rejects the system temp root", not own_temp(tempfile.gettempdir()))
        report("S3. own_temp accepts this run's root and descendants",
               own_temp(tmp) and own_temp(vault) and own_temp(state.parent))
        report("S4. own_temp rejects a same-prefix directory from another run",
               not own_temp(Path(tempfile.gettempdir()) / "toolgate-test-not-this-run"))

        # --- discovery -------------------------------------------------------------
        write_test("test_ok.py", TEST_OK)
        att().joinpath("tool_x.py").write_text("# a tool with no test\n", encoding="utf-8")
        (vault / ".hidden" / "tests").mkdir(parents=True)
        (vault / ".hidden" / "tests" / "test_ignored.py").write_text("x=1\n", encoding="utf-8")
        (vault / "Ops" / "Gate Demo" / "test_outside_attachments.py").write_text(
            "x=1\n", encoding="utf-8")

        code, out = run(base("list"))
        report("1. discovers tests under attachments/", code == 0 and "test_ok.py" in out, out)
        report("2. ignores dot-directories (they own their own checks)",
               "test_ignored" not in out, out)
        report("3. ignores .py outside an attachments/ folder",
               "test_outside_attachments" not in out, out)
        report("4. reports tools with no test beside them", "tool_x.py" in out, out)

        # --- running ---------------------------------------------------------------
        code, out = run(base("run"))
        report("5. all suites green -> exit 0", code == 0 and "ALL PASS" in out, out)
        report("6. a green run writes the marker", state.is_file(), str(state))
        report("7. suites really execute (not just counted on disk)", runs_count() == 1,
               str(runs_count()))

        code, out = run(base("run", "--if-stale"))
        report("8. --if-stale skips when nothing changed",
               code == 0 and "Skipped" in out and runs_count() == 1, out)

        att().joinpath("tool_x.py").write_text("# edited\n", encoding="utf-8")
        time.sleep(1.1)                           # second-resolution mtime
        att().joinpath("tool_x.py").write_text("# edited twice\n", encoding="utf-8")
        code, out = run(base("run", "--if-stale"))
        report("9. touching a TOOL re-runs the suite, not just touching a test",
               code == 0 and "Running because" in out and runs_count() == 2, out)

        # --- catching red ----------------------------------------------------------
        write_test("test_red.py", TEST_RED)
        code, out = run(base("run"))
        report("10. a red suite -> exit 1, named in the summary",
               code == 1 and "FAILED 1/2" in out and "test_red.py" in out, out)
        report("11. the tail of the failing suite's output is shown", "toy suite red" in out, out)

        before = json.loads(state.read_text(encoding="utf-8")).get("last_ok")
        code, out = run(base("run"))
        after = json.loads(state.read_text(encoding="utf-8")).get("last_ok")
        report("12. a RED run never updates the green marker (the gate must keep firing)",
               code == 1 and before == after, "%s vs %s" % (before, after))

        # --- the Stop hook ---------------------------------------------------------
        code, out = run(base("hook-stop"), stdin=stop_payload())
        report("13. hook-stop: changed tooling + red suite -> exit 2 blocks the turn",
               code == 2 and "TOOLING GATE" in out, out)

        code, out = run(base("hook-stop"), stdin=stop_payload(active=True))
        report("14. already blocked this turn -> does not block again (no trap)",
               code == 0 and "Already blocked" in out, out)

        code, out = run(base("hook-stop"), stdin=stop_payload(),
                        env_extra={"KB_TOOLING_GATE_OFF": "1"})
        report("15. KB_TOOLING_GATE_OFF=1 disables the gate", code == 0 and out.strip() == "", out)

        code, out = run(base("hook-stop"), stdin="{ not json")
        report("16. a malformed payload does not crash the hook", code in (0, 2), out)

        att().joinpath("test_red.py").unlink()
        run(base("run"))                          # back to green, new marker
        n = runs_count()
        code, out = run(base("hook-stop"), stdin=stop_payload())
        report("17. hook-stop with nothing changed is silent and runs no suite",
               code == 0 and out.strip() == "" and runs_count() == n, out + str(runs_count()))

        # A sync client, a restore or a checkout rewrites timestamps and leaves every byte
        # alone. That is not a change. (The other direction - content changed - is case 9.)
        tool = att().joinpath("tool_x.py")
        stamp = (tool.stat().st_mtime_ns // 10 ** 9 - 5) * 10 ** 9
        os.utime(tool, ns=(stamp, stamp))
        code, out = run(base("hook-stop"), stdin=stop_payload())
        report("17a. only the TIMESTAMP of a tool moved, content intact -> silent, runs no suite",
               code == 0 and out.strip() == "" and runs_count() == n
               and tool.stat().st_mtime_ns == stamp, out + str(runs_count()))

        # --- parallel runs ---------------------------------------------------------
        # Each toy suite records the interval it was alive. The measurement is whether
        # intervals OVERLAP, never how many seconds anything took.
        def timed_suite(name, extra=""):
            return ("import pathlib, time\n" + extra +
                    "t0 = time.time()\ntime.sleep(2)\n"
                    "pathlib.Path(__file__).with_name('span_%s.txt').write_text("
                    "'%%r %%r' %% (t0, time.time()))\nprint('[PASS] lived')\n" % name)

        def span(name):
            a, b = att().joinpath("span_%s.txt" % name).read_text().split()
            return float(a), float(b)

        def overlap(x, y):
            return x[0] < y[1] and y[0] < x[1]

        for name in ("a", "b"):
            write_test("test_par_%s.py" % name, timed_suite(name))
        write_test("test_alone.py", timed_suite("alone", "# selfcheck: exclusive\n"))
        code, out = run(base("run", "--jobs", "3"))
        sa, sb, sx = span("a"), span("b"), span("alone")
        report("17b. --jobs 3 -> ordinary suites run at the SAME time, and the run is green",
               code == 0 and "ALL PASS" in out and overlap(sa, sb), out + repr((sa, sb)))
        report("17c. a suite declaring `# selfcheck: exclusive` overlaps NO other suite",
               code == 0 and not overlap(sx, sa) and not overlap(sx, sb), repr((sa, sb, sx)))

        code, out = run(base("run"))
        sa, sb = span("a"), span("b")
        report("17d. without --jobs the run stays serial (parallel is opt-in)",
               code == 0 and not overlap(sa, sb), out + repr((sa, sb)))
        for name in ("par_a", "par_b", "alone"):
            att().joinpath("test_%s.py" % name).unlink()

        # Two suites fight over one lock file: together exactly one is red, alone both pass.
        # That red is a broken measurement - re-run it alone, and SAY that it was re-run.
        contend = ("import pathlib, sys, time\n"
                   "k = pathlib.Path(__file__).with_name('lock.txt')\n"
                   "try:\n    k.open('x').close()\n"
                   "except FileExistsError:\n    print('[FAIL] lost the lock'); sys.exit(1)\n"
                   "time.sleep(2)\nk.unlink()\nprint('[PASS] held the lock')\n")
        for name in ("a", "b"):
            write_test("test_contend_%s.py" % name, contend)
        run(base("forget"))
        code, out = run(base("run", "--jobs", "3"))
        report("17e. red ONLY under parallel load -> re-run alone, green, and reported",
               code == 0 and "ALL PASS" in out and "RE-RUN ALONE" in out, out)
        for name in ("a", "b"):
            att().joinpath("test_contend_%s.py" % name).unlink()
        run(base("forget"))
        run(base("run"))                          # the mark the next block expects

        # --- edges -----------------------------------------------------------------
        write_test("test_slow.py", TEST_SLOW)
        code, out = run(base("run", "--timeout", "2"))
        report("18. a hanging suite is failed on timeout, never hangs the gate",
               code == 1 and "test_slow.py" in out and "exceeded 2s" in out, out)
        att().joinpath("test_slow.py").unlink()

        wipe(att())
        run(base("forget"))     # no prior mark: an empty vault is genuinely nothing to do
        code, out = run(base("run"))
        report("19. a vault with no suites, and no mark to lose, exits 0 and says so",
               code == 0 and "No suites found" in out, out)

        code, out = run(["run", "--vault", str(tmp / "does-not-exist"), "--state", str(state)])
        report("20. a --vault typo is rejected instead of reporting a false green",
               code == 2 and "not a vault root" in out, out)

        # --- measure the suite, do not ask it ---------------------------------------
        reset()
        write_test("test_ok.py", TEST_OK)                  # two assertion lines
        write_test("test_rollup.py", TEST_ROLLUP)          # seven, via one roll-up line
        code, out = run(base("run"))
        report("21. assertions are counted from the output, and shown per suite",
               code == 0 and "2 assertions" in out, out)
        report("22. a roll-up `PASS n/m` counts the LEFT side, not the single line",
               code == 0 and "7 assertions" in out, out)
        report("23. the green mark stores the per-suite counts to compare against",
               mark().get("counts", {}).get("test_ok.py") == 2, json.dumps(mark()))

        write_test("test_ok.py", TEST_THIN)                # a case quietly disappears
        code, out = run(base("run"))
        report("24. green suites measuring LESS than last time -> blocked",
               code == 1 and "COVERAGE FELL" in out, out)
        report("25. the drop names the suite and both numbers",
               "test_ok.py: 2 -> 1 assertions" in out, out)
        report("26. no tolerance threshold: losing one assertion is enough",
               code == 1, out)

        code, out = run(base("accept", "--reason", "the second case was redundant"))
        report("27. accept --reason lowers the mark instead of switching the gate off",
               code == 0 and "ACCEPTED" in out, out)
        report("28. the acceptance is recorded with its reason, not applied silently",
               (mark().get("accepted") or [{}])[-1].get("reason") == "the second case was"
               " redundant", json.dumps(mark().get("accepted")))
        code, out = run(base("run"))
        report("29. after accepting, the lowered count is the new baseline",
               code == 0 and "ALL PASS" in out, out)

        # "Accepted" must mean the record can be READ BACK from the mark file. Seen in
        # practice: a write-up said the mark was lowered, while the state the real gate
        # reads still held the old mark and no record at all.
        write_test("test_rollup.py", "print('PASS 5/7')\n")          # 7 -> 5: needs accept
        spec_acc = importlib.util.spec_from_file_location("gate_accept", SCRIPT)
        gate_acc = importlib.util.module_from_spec(spec_acc)
        spec_acc.loader.exec_module(gate_acc)
        lf, held = gate_acc._busy_lock(state)
        try:
            code, out = run(base("accept", "--reason", "runner busy"))
        finally:
            gate_acc._unlock(lf)
        report("29b. another runner holds the lock -> accept exits 2 and does NOT claim it",
               held and code == 2 and "NOT ACCEPTED" in out
               and mark().get("counts", {}).get("test_rollup.py") == 7, out)

        # A real failed write (read-only mark file), not a test-only switch: the old
        # save_state swallowed the OSError and the run still printed "ACCEPTED", exit 0.
        import stat as _stat
        probe = state.with_name("probe-readonly.json")
        probe.write_text("{}", encoding="utf-8")
        os.chmod(str(probe), _stat.S_IREAD)
        src = state.with_name("probe-src.json")
        src.write_text("{}", encoding="utf-8")
        try:
            os.replace(str(src), str(probe))
            blocks = False
        except OSError:
            blocks = True
        finally:
            os.chmod(str(probe), _stat.S_IWRITE | _stat.S_IREAD)
            probe.unlink(missing_ok=True)
            src.unlink(missing_ok=True)
        if not blocks:
            print("[SKIP] 29c. this OS lets os.replace overwrite a read-only file - cannot"
                  " stage a failed write (POSIX/root)")
        else:
            before = state.read_bytes()
            os.chmod(str(state), _stat.S_IREAD)
            try:
                code, out = run(base("accept", "--reason", "write fails"))
            finally:
                os.chmod(str(state), _stat.S_IWRITE | _stat.S_IREAD)
            report("29c. a failed mark write -> accept exits 2, says COULD NOT SAVE, mark"
                   " file unchanged byte for byte",
                   code == 2 and "COULD NOT SAVE" in out and "- ACCEPTED" not in out
                   and state.read_bytes() == before, out)

        code, out = run(base("accept", "--reason", "rollup trimmed"))
        report("29d. a successful accept names the mark file it read the record back from",
               code == 0 and "- ACCEPTED" in out and str(state) in out
               and (mark().get("accepted") or [{}])[-1].get("reason") == "rollup trimmed",
               out)

        n_records = len(mark().get("accepted") or [])
        code, out = run(base("accept", "--reason", "nothing fell"))
        report("29e. accept with nothing fallen says so, names the mark, writes no record",
               code == 0 and "NOTHING TO ACCEPT" in out and str(state) in out
               and len(mark().get("accepted") or []) == n_records, out)

        code, out = run(base("accept"))
        report("30. accept with no reason is refused, never defaulted",
               code == 2 and "requires --reason" in out, out)

        att().joinpath("test_rollup.py").unlink()
        code, out = run(base("run"))
        report("31. deleting a whole suite is a coverage loss too (no output to inspect)",
               code == 1 and "gone from disk" in out and "test_rollup.py" in out, out)

        # --- the value that has no delta --------------------------------------------
        reset()
        write_test("test_ok.py", TEST_OK)
        write_test("test_mute.py", TEST_MUTE)
        code, out = run(base("run"))
        report("32. a suite that runs green while asserting nothing is refused",
               code == 1 and "MUTE SUITE" in out and "test_mute.py" in out, out)
        report("33. a mute run records no green mark (or the next turn goes quiet)",
               not state.is_file(), str(state))
        code, out = run(base("accept", "--reason", "let it be"))
        report("34. mute gets NO acceptance path - silence is not a lowered mark",
               code == 1 and "MUTE SUITE" in out, out)

        att().joinpath("test_mute.py").unlink()
        write_test("test_skipped.py", TEST_SKIPPED)
        code, out = run(base("run"))
        report("35. a suite that declares its gaps in full is not mute",
               code == 0 and "MUTE" not in out and "NOT FULLY MEASURED" in out, out)

        att().joinpath("test_skipped.py").unlink()
        write_test("test_silent_red.py", "raise SystemExit(1)\n")
        code, out = run(base("run"))
        report("36. a RED suite that printed nothing is reported red, not mute",
               code == 1 and "MUTE" not in out, out)

        # --- the value that is counted twice ----------------------------------------
        # Case 22 asks about a roll-up standing alone. Nothing mixed both spellings, so a
        # suite printing a label per assertion AND a roll-up of the same assertions was
        # silently counted 2n.
        reset()
        write_test("test_double.py",
                   "for t in ('a', 'b', 'c'):\n    print('[PASS] ' + t)\n"
                   "print('PASS 3/3')\n")
        code, out = run(base("run"))
        report("36b. labels per assertion PLUS a roll-up of them -> refused as DOUBLE-COUNTED",
               code == 1 and "DOUBLE-COUNTING SUITE" in out and "test_double.py" in out
               and "1 DOUBLE-COUNTED" in out, out)
        report("36c. a double-counting run records no green mark (it would be twice the truth)",
               not state.is_file(), str(state))
        code, out = run(base("hook-stop"), stdin=stop_payload())
        report("36d. hook-stop blocks on it and `accept` is no way out",
               code == 2 and "TWICE" in out and "test_double.py" in out
               and run(base("accept", "--reason", "let it be"))[0] == 1, out)
        # A deliberate mix: four labelled guard cases plus a roll-up for bare asserts. Fewer
        # labels than the roll-up's left side, so they cannot be the same assertions.
        write_test("test_double.py",
                   "for t in ('S1', 'S2', 'S3', 'S4'):\n    print('[PASS] ' + t)\n"
                   "print('PASS 11/11')\n")
        code, out = run(base("run"))
        report("36e. 4 guard labels + `PASS 11/11` is a deliberate mix -> not flagged, counts 15",
               code == 0 and "DOUBLE-COUNT" not in out and "15 assertions" in out, out)

        # --- assertions that cannot fail ---------------------------------------------
        # Every door above asks whether a suite ran, spoke, or shrank. This suite speaks,
        # passes, counts five assertions - and catches nothing. Lines 4-8 are one shape each.
        reset()
        write_test("test_junk.py",
                   "def report(t, ok):\n    print(('[PASS] ' if ok else '[FAIL] ') + t)\n"
                   "x, t = 1, type('T', (), {'assertEqual': lambda s, a, b: report('eq', a == b),"
                   " 'assertTrue': lambda s, a: report('true', a)})()\n"
                   "assert True\n"
                   "report('self', x == x)\n"
                   "report('const', True)\n"
                   "t.assertEqual(x, x)\n"
                   "t.assertTrue(1)\n")
        code, out = run(base("run"))
        report("36f. constant assert / self-comparison / constant PASS -> refused as JUNK, by line",
               code == 1 and "1 JUNK" in out
               and all(s in out for s in ("test_junk.py line 4: constant assert",
                                          "test_junk.py line 5: compared with itself",
                                          "test_junk.py line 6: constant PASS",
                                          "test_junk.py line 7: compared with itself",
                                          "test_junk.py line 8: constant assert")), out)
        report("36g. a run with junk assertions records no green mark",
               not state.is_file(), str(state))
        code, out = run(base("hook-stop"), stdin=stop_payload())
        report("36h. hook-stop blocks on it and `accept` is no way out",
               code == 2 and "CANNOT FAIL" in out and "test_junk.py line 6" in out
               and run(base("accept", "--reason", "let it be"))[0] == 1, out)
        # Negative control: shapes that ARE real tests - the control flow is the comparison,
        # two calls are a determinism check, `!=` probes NaN, `True` is an argument.
        write_test("test_junk.py",
                   "def report(t, ok):\n    print(('[PASS] ' if ok else '[FAIL] ') + t)\n"
                   "def f(a=None, b=None):\n    return 1\n"
                   "try:\n    int('x')\nexcept ValueError:\n    report('raises', True)\n"
                   "else:\n    report('raises', False)\n"
                   "if f() == 1:\n    report('branch', True)\n"
                   "nan = float('nan')\n"
                   "report('nan', nan != nan)\n"
                   "report('determinism', f() == f())\n"
                   "report('argument', f(True, True) == 1)\n")
        code, out = run(base("run"))
        report("36i. try/except, if, f()==f(), x!=x, True as an argument -> not junk",
               code == 0 and "JUNK" not in out, out)

        # --- anonymous temp dirs in a TOOL, not a test --------------------------------
        # The suite is green and clean; the culprit is the tool next to it. A regex for the
        # empty call `mkdtemp()` misses every line below except line 5.
        reset()
        write_test("test_temp.py", "print('[PASS] clean suite')\n")
        tool = att() / "make_temp.py"
        tool.write_text("import tempfile as tf\nfrom tempfile import mkdtemp as md\n"
                        "tf.mkdtemp(dir='x')\n"
                        "tf.TemporaryDirectory(suffix='-w')\n"
                        "md()\n"
                        # One positional argument is `suffix`, short of `prefix` (1 / 5).
                        "tf.mkdtemp('-suffix')\n"
                        "tf.NamedTemporaryFile('w', delete=False)\n", encoding="utf-8")
        code, out = run(base("run"))
        report("36j. a tool creating temp dirs with no prefix -> refused, by file and line",
               code == 1 and "1 ANONYMOUS TEMP" in out
               and all(s in out for s in ("make_temp.py line 3: mkdtemp()",
                                          "make_temp.py line 4: TemporaryDirectory()",
                                          "make_temp.py line 5: mkdtemp()",
                                          "make_temp.py line 6: mkdtemp()",
                                          "make_temp.py line 7: NamedTemporaryFile()")), out)
        report("36k. a run with an anonymous temp dir records no green mark",
               not state.is_file(), str(state))
        code, out = run(base("hook-stop"), stdin=stop_payload())
        report("36l. hook-stop blocks on it and `accept` is no way out",
               code == 2 and "ANONYMOUS temp dir" in out and "make_temp.py line 3" in out
               and run(base("accept", "--reason", "let it be"))[0] == 1, out)
        # Negative control: a prefix by keyword or position, unreadable `**kwargs`, and a
        # local function that only shares the name `mkdtemp`.
        tool.write_text("import tempfile\n"
                        "tempfile.mkdtemp(prefix='kb-')\n"
                        "tempfile.mkdtemp('', 'kb-')\n"
                        "tempfile.NamedTemporaryFile('w', prefix='kb-', delete=False)\n"
                        "tempfile.TemporaryDirectory(**{'prefix': 'kb-'})\n"
                        "def mkdtemp():\n    return 'x'\n"
                        "mkdtemp()\n", encoding="utf-8")
        code, out = run(base("run"))
        report("36m. prefix by keyword/position, **kwargs, a same-named local -> not anonymous",
               code == 0 and "ANONYMOUS" not in out, out)

        # --- broken measurement: a missing library ----------------------------------
        reset()
        write_test("test_ok.py", TEST_OK)
        write_test("test_nolib.py", TEST_NOLIB)
        code, out = run(base("run"))
        report("37. a missing library is MISSING-LIB, not FAIL",
               code == 1 and "MISSING-LIB" in out and "could not be measured" in out, out)
        report("38. it blocks exactly as hard as red - a label is not an escape hatch",
               code == 1 and not state.is_file(), out)
        report("39. the repair names the interpreter that ran the tests, never `pip install <unknown module>`",
               sys.executable in out and "Do NOT edit the code" in out
               and "pip install definitely_not_installed_xyz" not in out
               and "do NOT pip install it by name" in out
               and "definitely_not_installed_xyz" in out, out)

        att().joinpath("test_nolib.py").unlink()
        write_test("test_nolib_skip.py", TEST_NOLIB_SKIP)
        code, out = run(base("run"))
        report("40. false green: exits 0 but declares a missing lib -> still caught",
               code == 1 and "MISSING-LIB" in out, out)

        # --- broken measurement: a document held open -------------------------------
        reset()
        write_test("test_ok.py", TEST_OK)
        doc = att() / "ledger.xlsx"
        doc.write_bytes(b"toy workbook")
        write_test("test_reads_doc.py",
                   "import pathlib\n"
                   "print('[PASS] opens the workbook')\n"
                   "open(pathlib.Path(__file__).with_name('ledger.xlsx'), 'rb').read()\n")
        release = hold_file(doc)
        if release:
            code, out = run(base("run"))
            report("41. a document genuinely held open is LOCKED-FILE, not FAIL",
                   code == 1 and "LOCKED-FILE" in out, out)
            report("42. it blocks and records no green mark",
                   code == 1 and not state.is_file(), out)
            report("43. the message says it re-checked, and names the document",
                   "RE-CHECKED" in out and "ledger.xlsx" in out, out)
            release()
            code, out = run(base("run"))
            report("44. closing the document makes it green - the code was never broken",
                   code == 0 and "ALL PASS" in out, out)
        else:
            for n, what in ((41, "a document genuinely held open is LOCKED-FILE"),
                            (42, "it blocks and records no green mark"),
                            (43, "the message says it re-checked, and names the document"),
                            (44, "closing the document makes it green")):
                print("[SKIP] %d. %s - this platform cannot hold a file that way" % (n, what))

        # The re-derivation cases need no real lock: they are about NOT trusting the text.
        reset()
        write_test("test_ok.py", TEST_OK)
        write_test("test_fake_lock.py", TEST_FAKE_LOCK)
        code, out = run(base("run"))
        report("45. output CLAIMING a lock, on a file that opens fine, stays FAIL",
               code == 1 and "LOCKED-FILE" not in out and "FAILED" in out, out)

        att().joinpath("test_fake_lock.py").unlink()
        write_test("test_lock_other.py", TEST_LOCK_OTHER)
        code, out = run(base("run"))
        report("46. a permission error on a non-office file is never given that diagnosis",
               code == 1 and "LOCKED-FILE" not in out, out)

        att().joinpath("test_lock_other.py").unlink()
        write_test("test_mentions.py", TEST_GREEN_MENTIONS)
        code, out = run(base("run"))
        report("47. a GREEN suite printing that string keeps its pass",
               code == 0 and "ALL PASS" in out, out)

        # --- the hook names the cause -----------------------------------------------
        reset()
        write_test("test_ok.py", TEST_OK)
        run(base("run"))                                   # establish a green mark
        write_test("test_mute.py", TEST_MUTE)
        code, out = run(base("hook-stop"), stdin=stop_payload())
        report("48. the hook names the CAUSE, instead of blaming code that is fine",
               code == 2 and "asserting NOTHING" in out, out)

        # --- the instrument itself has to be deterministic ---------------------------
        reset()
        # A separator outside ASCII, in the one place where losing it changes a NUMBER:
        # if the child's output is decoded through a locale codec, this arrives mangled,
        # the roll-up pattern misses, and the suite counts 1 instead of 7 - a coverage
        # mark that drifts with whichever shell launched the runner.
        write_test("test_unicode.py", "print('PASS 7/7 \\u00b7 toy rollup suite')\n")
        code, out = run(base("run"))
        report("49. non-ASCII from a suite survives the pipe, so the count cannot drift",
               code == 0 and "7 assertions" in out, out)

        # --- one host, two vaults -------------------------------------------------
        # The default state used to be keyed by hostname alone. Running this vault first
        # and another vault second therefore made the second run inherit test_unicode.py
        # as vanished coverage. Worse, an accepted or green run could overwrite the first
        # vault's mark. Both commands deliberately omit --state to exercise the default.
        default_cache = tmp / "default-cache"
        default_env = {"LOCALAPPDATA": str(default_cache)}
        code, out = run(["--vault", str(vault), "run"], env_extra=default_env)
        marks_before = set((default_cache / "kb-tooling-selfcheck").glob("state-*.json"))
        report("50. the default marker is written in a vault-specific namespace",
               code == 0 and len(marks_before) == 1, out)

        other_vault = tmp / "other vault"
        (other_vault / ".obsidian").mkdir(parents=True)
        other_test = other_vault / "Ops" / "Other Gate" / "attachments" / "test_other.py"
        other_test.parent.mkdir(parents=True)
        other_test.write_text("print('[PASS] other vault assertion')\n", encoding="utf-8")
        code, out = run(["--vault", str(other_vault), "run"], env_extra=default_env)
        marks_after = set((default_cache / "kb-tooling-selfcheck").glob("state-*.json"))
        report("51. a second vault on the same host does not inherit the first vault's tests",
               code == 0 and "test_other.py" in out and "test_unicode.py" not in out, out)
        report("52. the two vaults keep separate default markers",
               len(marks_after) == 2 and marks_before < marks_after,
               "before=%r after=%r" % (marks_before, marks_after))

        # --- one vault, two interpreters -----------------------------------------
        # A host+vault namespace still lets a full Python stamp green for a different
        # Python that lacks a library. Model two interpreter identities directly so the
        # regression stays deterministic on machines that only have one Python installed.
        spec_runtime = importlib.util.spec_from_file_location("gate_runtime", SCRIPT)
        gate_runtime = importlib.util.module_from_spec(spec_runtime)
        spec_runtime.loader.exec_module(gate_runtime)
        executable_old = gate_runtime.sys.executable
        prefix_old = gate_runtime.sys.prefix
        try:
            gate_runtime.sys.executable = str(tmp / "runtime-a" / "python.exe")
            gate_runtime.sys.prefix = str(tmp / "runtime-a")
            marker_a = gate_runtime.state_path(vault)
            marker_a_again = gate_runtime.state_path(vault)
            gate_runtime.sys.executable = str(tmp / "runtime-b" / "python.exe")
            gate_runtime.sys.prefix = str(tmp / "runtime-b")
            marker_b = gate_runtime.state_path(vault)
        finally:
            gate_runtime.sys.executable = executable_old
            gate_runtime.sys.prefix = prefix_old
        report("53. two interpreters on one host+vault keep separate default markers",
               marker_a != marker_b, "A=%s\nB=%s" % (marker_a, marker_b))
        report("54. the interpreter namespace is stable and does not expose its path",
               marker_a == marker_a_again
               and "runtime-a" not in marker_a.name.lower()
               and "python.exe" not in marker_a.name.lower(), str(marker_a))

        has_runtime_mark = hasattr(gate_runtime, "runtime_fingerprint")
        shared = tmp / "shared-explicit-state.json"
        if has_runtime_mark:
            runtime_a = gate_runtime.runtime_fingerprint()
            runtime_b = dict(runtime_a)
            runtime_b["executable"] = str(tmp / "runtime-b" / "python.exe")
            gate_runtime.save_state(shared, {"last_ok": time.time(),
                                             "signature": {"fixture.py": [1, 1]},
                                             "runtime": runtime_a})
            runtime_fn_old = gate_runtime.runtime_fingerprint
            try:
                gate_runtime.runtime_fingerprint = lambda: runtime_b
                should_run, reason = gate_runtime.stale(vault, shared)
            finally:
                gate_runtime.runtime_fingerprint = runtime_fn_old
        else:
            should_run, reason = False, "runtime fingerprint missing"
        report("55. an explicitly shared state still reruns when the interpreter changes",
               has_runtime_mark and should_run and "interpreter" in reason.lower(), reason)

        # An unknown module never becomes `pip install <module>`; known modules map to their
        # real package name (pptx -> python-pptx), and the Win32 imports collapse to one pywin32.
        cmd = gate_runtime.install_command(["pptx", "websocket", "win32api", "win32con",
                                            "pythoncom", "my_helper", "agent"])
        pip_line = cmd.splitlines()[0].rsplit(" install ", 1)[-1].split()
        report("56. install hint: real package names only, unknown modules listed for a manual check",
               sorted(pip_line) == ["python-pptx", "pywin32", "websocket-client"]
               and "my_helper" not in cmd.splitlines()[0] and "agent" not in cmd.splitlines()[0]
               and "check by hand: agent, my_helper" in cmd, cmd)
    finally:
        wipe(tmp)
        vault = None
        state = None
        temp_root = None

    print("\nRESULT: %s" % ("ALL PASS" if not failures else "%d FAILED" % failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
