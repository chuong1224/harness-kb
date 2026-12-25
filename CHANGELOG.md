# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.32.9] - 2026-12-25

### Fixed
- **The audit gate no longer drops accepted debt of a gate it did not run.** A run that skipped a
  gate, because none of its `paths` had changed, rewrote the baseline as if that gate had come back
  clean. The accepted finding and its reason disappeared, and the next run of that gate blocked on
  the same finding again. Now only a gate that ran can clear its own debt, including a
  `slow: gate ...` finding about it. Debt of a gate removed from the config is still dropped.
- **A tooling selfcheck test no longer fails because of where Python is installed.** Case 56 looked
  for the word `agent` in the whole install command, which includes the interpreter path, so it
  failed on a machine whose virtual environment lives under an `...-agent` folder. The package list
  itself was always correct and is still compared exactly.

## [1.32.8] - 2026-12-25

### Added
- **The blueprint's H1 section now says what to do with a count the checker cannot see.** The rules
  check covers marked numbers only; a sweep of our own rule documents found more than a dozen stale
  hand-typed ones behind a green gate. Three rules decide when a number gets a marker, gets left
  out, or gets a date.

## [1.32.7] - 2026-12-25

### Fixed
- **The blueprint's "mechanical lock" acceptance criterion is now ticked.** The lock, its hook and
  its tests have shipped for months, but the box was never updated. The criterion now also states
  the two limits section H4 already names: writes outside the agent's file tools, and sync delay
  between machines.

## [1.32.6] - 2026-12-25

### Changed
- **The blueprint's "Zero drift" acceptance criterion is now ticked, with its scope stated.** The
  daily rules check exited 0 on 39 consecutive days, against a target of 30. That covers counts
  carrying a marker. Hand-typed counts without a marker still drifted during the same run, and the
  criterion now says so.

## [1.32.5] - 2026-12-23

### Changed
- **The blueprint now treats the base model as a loop of its own.** New section "The model
  underneath is a moving part too": weekly transcript counts show substituted models, answer length
  and thinking speed, but not correctness, so a frozen question set scored by script covers that
  part. The section reports the calibration as it went, including the target difficulty that was not
  reached, the simulated detection power, and the usage limit the trials ran into. The loop table in
  section 4 gains the matching row, marked open.

## [1.32.4] - 2026-12-19

### Fixed
- **The blueprint's push-time fence now blocks when the remote branch is at a commit this machine
  does not have.** The documented design treated a missing object as "no evidence" and only warned,
  so `git push --force` without a fetch could erase the other machine's commit. The section explains
  why the missing object is itself the evidence, and adds a rule for testing guards: remove every
  other mechanism that would refuse the same action, or the test stays green with the guard off.

## [1.32.3] - 2026-12-19

### Fixed
- **The blueprint section "A routine that writes a file must commit it" now covers the failed
  commit.** The session ledger stayed staged when its commit was refused, and the sync gate refuses
  to run over a staged file, so a machine that was behind could not catch up and every retry failed.
  The section adds the rule: when the commit fails, unstage that one path and leave other staged
  files alone.

## [1.32.2] - 2026-12-18

### Changed
- **The blueprint section "A routine that writes a file must commit it" now covers shared files.**
  The inspector files new tasks after it closes a round, and those edits land in files other
  sessions also edit: the task registry, the rendered work map and the source note. The section
  adds the rule for that case: commit only what can be proven to be the writer's own change. Each
  file is compared with `HEAD` after the writer's own additions are removed. If any file holds
  another change, nothing is committed and the routine reports it. A partial commit would leave a
  note anchor without its task in the registry.

## [1.32.1] - 2026-12-17

### Changed
- **The blueprint section "A routine that writes a file must commit it" now covers the two outputs
  1.32.0 left open.** A session ledger written by an operating-system task commits itself from the
  tool, at most once a day, and a failed commit never changes the job's exit code. A retrieval
  catalog could not follow the pattern: a correct guard refuses to commit a derived file while any
  note is uncommitted, which held almost every day. Because the catalog can be rebuilt from the
  notes of any commit, it left version control instead, and the guard was narrowed to allow a staged
  removal of derived data while still refusing a change to its content. The section also records a
  trap met on the way: `git commit -- <file>` after `git rm --cached <file>` commits the file's disk
  content, not the removal.

## [1.32.0] - 2026-12-17

### Added
- **The two routine templates now commit the one note they write.** `kb-audit-daily` gains step 7
  (commit the audit report) and `kb-autofix-daily` gains step 3b (commit the handling log). Each
  commits by path — `git commit -- <note>` — so a file another stream has staged is never carried
  off under the routine's name; the audit step checks `git status --porcelain` first, because an
  unchanged report would make `git commit` exit 1 with "nothing to commit". A failed commit is
  reported in the final message and never retried, forced with `--no-verify` or undone with
  `git reset`. Both final-message formats gain a `commit` field, and both write boundaries now
  name this commit as the routine's only Git write.
- **A blueprint section, "A routine that writes a file must commit it".** Routine output used to
  reach version control only when a human session committed alongside it; measured when noticed,
  one log held six uncommitted daily entries (814 lines) and three reports had gone two weeks. The
  section gives the three-line pattern and why each detail is there, the reason a routine's output
  must join the declared list of routine-written files when commit messages carry a task label,
  why one routine that commits for everyone was rejected, why a tool commits its own output in
  code, and the evidence with its gap: eight commits in eight mornings for the first routine, and
  no real run yet for the three that got the step a week later.

### Changed
- Copies of the routine templates you deployed before this release do not change by themselves.
  Add the commit step to each deployed prompt by hand; the templates are not managed components.

## [1.31.1] - 2026-12-07

### Fixed
- **The tooling selfcheck no longer suggests `pip install <unknown module>`.** When a suite
  failed for want of a library, the repair hint built its pip line by assuming "package name
  == module name" for anything missing from `PIP_NAMES`. That invites installing whatever
  stranger owns the name on PyPI: an internal helper of yours, another app's module, or a
  typo. `install_command()` now puts only known packages on the pip line and lists every other
  name on its own line for a manual check. `PIP_NAMES` also gains the real package names for
  `win32api`, `win32con`, `win32process` (all `pywin32`), `pptx` (`python-pptx`), `websocket`
  (`websocket-client`), `openpyxl`, `comtypes` and `pypdf`. `test_tooling_selfcheck.py`:
  case 39 now requires that the unknown toy module is never offered to pip, and new case 56
  checks the package mapping; both fail on 1.31.0.

## [1.31.0] - 2026-12-06

### Added
- **A blueprint section on judging tests at the moment they are written:** "A gate can tell
  you a test ran — not that it would catch anything". The tooling gate measures whether a
  suite runs, speaks and keeps its size; it cannot tell whether a test would ever fail. The
  section gives the four questions to answer before adding or changing a test, the rule that
  a regression test must be shown red on the old code and green on the fix (with two worked
  cases), the usual shapes of a test that protects nothing, the tests that look like
  implementation details yet stay, the proof to keep before removing one, and its limit:
  here it is a written method, with no script reading the answers. Documentation only.

## [1.30.5] - 2026-12-06

### Removed
- **The standalone date-parsing case in `test_routine_guard.py`.** It called
  `report_date()` directly and checked one report line. Breaking `DEFAULT_DATE_PATTERN`
  three ways (dates with slashes, a broken `Last run` anchor, day-month-year order) on a
  copy of the guard already failed three `wait-report` cases through the real CLI with the
  case removed (today's report, report refreshed mid-wait, report dated tomorrow); the
  direct case only added a fourth failing label. The suite now has 12 assertions, all
  passing. No change to `routine_guard.py`.

## [1.30.4] - 2026-12-06

### Fixed
- **The blueprint's lock section now states when the hook fails open.** Since 1.30.3 a
  session with `$KB_CLAIM_STREAM` set is identified even without a session id, so
  "missing session id → allow" was no longer true. The fail-open case is now "no stream id"
  (neither a session id nor `$KB_CLAIM_STREAM`), in the bullet list and in the sequence
  diagram note. Documentation only; no code change.

## [1.30.3] - 2026-12-06

### Fixed
- **The `claim.py` hooks now honour `$KB_CLAIM_STREAM` like the CLI does.** The
  `PreToolUse` hook and the `SessionEnd` hook named the stream only by the first 12
  characters of the session id, while `claim.py --stream` defaults to `$KB_CLAIM_STREAM`
  first. A session running with that variable got two names: its edits were claimed under
  the session id, its `release` and commit tooling looked under the variable, and it blocked
  itself. Both hooks now use the variable (full name) first, then `session_id[:12]`. The
  hooks only see the variable when it is in the agent runtime's own environment, and the
  name must be unique per session, or parallel sessions become one stream to the lock.
- **Two new assertions in `test_claim.py` (22c, 23b).** 22c failed on 1.30.2 with "was not
  held"; 23b failed when only the `PreToolUse` hook was fixed, so a fix that leaves
  `SessionEnd` on the old name is caught.

## [1.30.2] - 2026-12-06

### Fixed
- **`atomic_write` in `harness.py` now rides out a short Windows file lock.** Antivirus, the
  search indexer or a cloud-sync client can hold a just-written file for a few hundred
  milliseconds; `os.replace` then failed with `PermissionError` (WinError 5) and the command
  stopped half-way. A new `replace_with_retry` retries only `PermissionError`, up to five
  tries with 0.1-0.4 s waits (about one second in total), then re-raises; every other error
  still surfaces at once. `test_harness.py` simulates the lock at `os.replace`: two transient
  denials now end in the new content with no temp file left, and a lasting lock still fails
  and keeps the old file.

## [1.30.1] - 2026-11-27

### Fixed
- **`claim.py release <file>` now frees the claim its own session's hook wrote.** The hook
  names a stream by the first 12 characters of the agent's session id, but the CLI defaulted
  `--stream` to `$KB_CLAIM_STREAM` or `manual`. A session that ran `release <file>` without
  `--stream` was told the file "was not held", and the claim kept blocking that same
  session's own commit tooling. The CLI now falls back to the first 12 characters of
  `$CLAUDE_CODE_SESSION_ID` before `manual`, the same name the hook uses.
- **Two new assertions in `test_claim.py` (22b0, 22b).** 22b failed on the previous release
  with "was not held"; 22b0 proves the hook really held the file, so the failure is for the
  stated reason. The test runner now also strips `CLAUDE_CODE_SESSION_ID` from the child
  environment, so the other cases keep their explicit stream names.

## [1.30.0] - 2026-11-12

### Added
- **`audit_gate.py` treats a gate that slows down as a finding.** Every run records how long
  each gate took. A gate with `"slow_seconds": N` in its config that runs over N seconds on
  two consecutive runs produces the finding `slow: gate ...`. It goes through the baseline
  like any other finding: new blocks once, a fix makes it disappear, `accept --why` tolerates
  it on the record.

  One slow run never counts, because a sync client or a cold disk can multiply a run by ten;
  the count starts over after any run under the threshold. The finding key holds the
  threshold and never the measured seconds, which change on every run. The threshold is
  opt-in: a gate without `slow_seconds` is timed but never flagged. `status` shows the last
  measured time of every gate.

  The reason: on the vault this gate was built for, one checker went from 0.4 s to 24 s in
  three months and nothing reported it. A gate that outgrows the hook budget reports "not
  run" and blocks a session that did nothing wrong.
- **Five new assertions in block 15 of `test_audit_gate.py`.** One failed on the previous
  release. Three deliberate mutations (flag on the first slow run, never clear the flag, make
  the threshold apply without being declared) each turn the matching assertions red. The stub
  sleeps 2.5 s against a 1 s threshold; the assertions read exit codes and finding keys.
- **`examples/rules/gates.example.json` documents `slow_seconds`** and sets it on the two fast
  gates.
- **`docs/blueprint.md`: "A gate that slows down is a finding too".**

## [1.29.0] - 2026-11-12

### Added
- **`tooling_selfcheck.py` can run suites in parallel: `--jobs N` or `KB_TOOLING_JOBS`.** A
  serial full run outgrows the time limit of an end-of-turn hook. From then on the gate cannot
  return to green by itself: it never finishes, so it never writes the mark, so it runs again
  next turn. On the vault this runner was built for, 66 suites took about 910 seconds serial and
  about 172 seconds at six jobs, with the same assertion count for every suite.

  The default stays serial. Parallel is only safe for suites that keep to their own temp
  directory, and the runner cannot know that. Three rules apply when it is on:
  - A suite with a `# selfcheck: exclusive` comment line runs alone, after the parallel phase.
    Use it for a suite that mutates real vault documents and restores them.
  - A suite that is red in the parallel phase is re-run alone, and the second result is the
    verdict. The first parallel full run had one red suite because the operating system refused
    a file rename in that suite's own temp directory while the machine was busy.
  - The re-run is printed on a `~ RE-RUN ALONE` line. A suite that appears there run after run
    only breaks under load, and that is worth a look.
- **Five new cases, 17a-17e, in `test_tooling_selfcheck.py`.** 17a failed on the previous
  release. Four deliberate mutations (compare the timestamp again, ignore the exclusive marker,
  drop the re-run, make parallel the default) each turn exactly one case red. The parallel cases
  measure whether the intervals of toy suites overlap, never how many seconds anything took.
- **`docs/blueprint.md`: "A timestamp is not a change, and selection does not help when the
  shared part moved".** The two failures behind this release, and why each hid the other.

### Changed
- **The tooling fingerprint is content, not modification time.** It was `[mtime, size]`. A sync
  client, a restore or a checkout rewrites timestamps and leaves every byte alone, and the gate
  read that as a change and re-ran the suite. Each entry is now `[mtime_ns, size, sha1]` and
  "changed" is decided by size and hash. The timestamp only saves re-reading a file whose time
  and size did not move, so the quiet path still costs one `stat` per file.

  A green mark written by an earlier release has no hashes. It is treated as changed, so the
  first hook after upgrading does one full run and rewrites the mark.

## [1.28.0] - 2026-10-23

### Added
- **`tooling_selfcheck.py` refuses anonymous temp directories.** Without a prefix,
  `tempfile` names its result `tmp` plus eight random characters, which points at nobody.
  When a child process loses its environment (no TEMP/TMP), `gettempdir()` falls back to the
  current directory, which for a vault script is the vault root, so a leftover can sit in
  the knowledge base under a name nobody can trace.

  The runner now parses every tooling file under `attachments/` on each run, not only the
  suites that ran, because the culprit is usually a tool. It flags `TemporaryDirectory`,
  `mkdtemp`, `mkstemp` and `NamedTemporaryFile` from `tempfile` (including aliased imports)
  when there is no `prefix=` and too few positional arguments to reach `prefix`. A call with
  `**kwargs` is left alone, because its contents cannot be read. It blocks like a mute suite:
  no green mark, `run` exits 1, the Stop hook exits 2 and names the file and line, and
  `accept` is no way out. Files are filtered on the word `tempfile` before parsing, so most
  are never parsed.
- **Four new cases, 36j-36m, in `test_tooling_selfcheck.py`.** 36j-36l failed on the old
  code and pass on the change. 36m is the negative control. Four deliberate mutations of the
  scanner (dropping the keyword/positional exemptions, accepting a bare `mkdtemp` without the
  import, moving either prefix position to 0) each turn a case red.

### Fixed
- **Six anonymous temp directories in this repository's own tests.** `test_drift_check.py`
  (5) and `test_worklist.py` (1) called `tempfile.TemporaryDirectory()` with no prefix. They
  now pass `harness-kb-drift-` and `harness-kb-worklist-`. The new scanner finds exactly
  those six lines on the previous release and none on this one.

## [1.27.0] - 2026-10-23

### Added
- **`tooling_selfcheck.py` refuses assertions that cannot fail.** Every earlier door asks
  whether a suite ran, spoke, or shrank; none asks whether it can catch anything. A suite
  that prints `[PASS]` after comparing nothing was counted as coverage and then locked into
  the mark. A review checklist covers this, but it only binds the agents that load it.

  The runner now parses each suite it just ran and flags exactly three shapes that cannot
  mean anything: a constant assert (`assert True`, `assertTrue(1)`), a call-free value
  compared with itself (`x == x`, `assertEqual(x, x)`), and `report(name, True)` on a
  straight-line path. It blocks like a mute suite: no green mark is written, `run` exits 1,
  the Stop hook exits 2 and names the file and line, and `accept` is no way out. A constant
  inside try/except, if, while, with or and/or is left alone, because there the control flow
  is the comparison; so are `f() == f()` (determinism), `x != x` (NaN probe) and `True` as an
  argument. An expectation computed by the function under test through a variable is not
  caught: syntax cannot tell it from a real test, and one false alarm gets a gate switched off.
- **Four new cases, 36f-36i, in `test_tooling_selfcheck.py`.** 36f-36h failed on the old
  code (a toy suite with five junk lines ran `ALL PASS`) and pass on the change. 36i is the
  negative control; three deliberate mutations of the scanner each turn it red.

## [1.26.1] - 2026-10-15

### Fixed
- **`test_drift_check.py` did not test the two sweeps that only warn.** `check_rules_drift.py`
  warns when a document still mentions a retired tag, and when a hand-typed count without a
  marker disagrees with the source. Switching either check off left every case green: a
  warning keeps the exit code at 0, and no case looked for the warning text.
- **Two new cases, with a `warn_case` helper.** Each case adds one line to the rules document
  and demands exit 0, the warning text present, and the same text absent from the untouched
  baseline. Without the last part, a dead check would pass whenever another line already
  printed the same words. Both cases fail with the check switched off and pass on the
  shipped checker. The checker itself is unchanged.

## [1.26.0] - 2026-10-15

### Added
- **`tooling_selfcheck.py` refuses a suite that counts its assertions twice.** A suite that
  prints a `[PASS]` label for every assertion and then a roll-up `PASS n/m` of the same
  assertions was counted 2n: `count_assertions` adds the labels and the roll-up's left side.
  The coverage mark was inflated, and deleting one assertion made it fall by two. In the
  private vault this hid in ten suites at once: 447 assertions reported, 257 real.

  The runner cannot know whether a roll-up overlaps the labels, so it uses a floor. When the
  labels outside the roll-up are at least the roll-up's left side, the suite is reported as
  `DOUBLE-COUNTING`. It blocks exactly like a mute suite: no green mark is written, `run`
  exits 1, the Stop hook exits 2 and names the suite, and `accept` is no way out, because
  this is a broken measurement, not coverage that fell for a reason. A deliberate mix, such
  as four labelled guard cases plus `PASS 11/11` for bare asserts, has fewer labels than the
  roll-up's left side and is not flagged.
- **Four new cases, 36b-36e, in `test_tooling_selfcheck.py`.** 36b-36d failed on the old
  code (the toy suite with three assertions was counted as six) and pass on the change. 36e
  is the negative control for the deliberate mix; it fails if the floor is lowered.

## [1.25.6] - 2026-10-14

### Fixed
- **`tooling_selfcheck.py accept` could say "accepted" when nothing was saved.** A
  write-up recorded a lowered coverage mark, but the state the real gate reads still held
  the old mark and no record. Four paths led there:
  - `save_state()` swallowed a failed write, and the run still printed
    `COVERAGE FELL - ACCEPTED` with exit 0;
  - when another runner held the lock, `accept` printed "Skipping this round" with exit 0;
  - a run that was not clean wrote nothing, and nothing said so at the `accept` call;
  - `accept` with nothing fallen stayed silent about which mark file it compared against.

  `accept` now reads the mark back from disk and prints `ACCEPTED` only when the counts and
  the record are there. It names the mark file and the interpreter, because each interpreter
  keeps its own mark and must accept separately. A failed write prints `COULD NOT SAVE` and
  exits 2. A busy lock prints `NOT ACCEPTED` and exits 2. A run that is not clean says
  nothing was written. With nothing fallen, `accept` prints `NOTHING TO ACCEPT` and the mark
  file. The `run` and Stop-hook paths behave as before.
- **Four new cases, 29b-29e, in `test_tooling_selfcheck.py`.** The failed-write case uses a
  real read-only mark file, not a test-only switch. It prints `[SKIP]` where the operating
  system lets `os.replace` overwrite a read-only file. All four cases failed on the old code
  and pass on the fix.

## [1.25.5] - 2026-10-04

### Fixed
- **The lifecycle suite left its whole workspace behind on every Windows run.**
  `test_harness.py` copies git repositories into a fresh `run-<uuid>` directory under
  `.test-tmp/`. Git marks its object files read-only on Windows, so
  `shutil.rmtree(..., ignore_errors=True)` gave up on them without a word. One clone had
  collected 24 leftover runs, about 25 MB, before this was noticed. The cleanup now makes a
  read-only file writable and retries, and a new assertion requires the workspace to be gone
  after the run. That assertion failed on the old code, for exactly this reason, before the
  fix went in.
- **The same cleanup now deletes only a workspace this run created.** The scratch directory
  can be moved with `HARNESS_TEST_TMP`, so "inside the scratch directory" is not ownership.
  `own_workspace()` accepts only a root this run created with `mkdir`, or a path inside it. As
  in the other suites, cases S1-S4 check that it:
  - rejects the current directory;
  - rejects the scratch root;
  - accepts this run's root;
  - rejects a sibling `run-*` directory.

## [1.25.4] - 2026-10-04

### Fixed
- **The auto-fix rollback on "drift check still reports errors" was never tested.**
  `verify_after` rolls a fix back in either of two cases:
  - the integrity gate is red;
  - the drift checker still reports errors.

  Case 5 covers only the first. Disabling the second branch left every case green. A new case
  5b runs a copy of `auto_fix.py` beside a wrapper of the real drift checker. Once the target
  has been fixed, the wrapper adds one error that the fixer does not own. The run must roll
  back and exit 1, and disabling the branch now turns 5b red.

### Removed
- **`KB_AUTOFIX_STREAM`, an environment override that nothing set.** The claim stream is
  always `autofix-<pid>`. The comment above that line already explains why the stream must be
  the script's own and never borrowed from the calling session.

## [1.25.3] - 2026-10-04

### Fixed
- **The audit-gate suite failed about half of its runs after 1.25.2.** Case 7 is meant to
  prove that a note change does not run the code suite. Since 1.25.2 it also requires that a
  gate ran at all, and that requirement exposed a fixture bug that had always been there:
  - `touch()` moved a file's mtime to "now + 2s";
  - the previous touch of the same file had moved it to "then + 2s";
  - when the steps in between finished within a second, both writes landed on the same
    whole second with the same size. The fingerprint then saw no change, nothing ran, and the
    old assertion passed on an empty run.

  `touch()` now always moves at least 2s past the file's own previous mtime. Measured: 5 of 10
  runs failed before the fix, 0 of 10 after it.
- **Two suites still deleted their temp directories without the ownership breaker.**
  `test_audit_gate.py` called a bare `rmtree`. `test_auto_fix.py` deleted any sandbox it was
  handed. Both now delete only through `own_temp()`/`wipe()`, which accept only a root this
  run created with its own `mkdtemp`, or a path inside such a root. Each suite gains cases
  S1-S4, as in the claim and tooling-selfcheck suites:
  - reject the current directory;
  - reject the system temp root;
  - accept this run's root;
  - reject a same-prefix directory that belongs to another run.

## [1.25.2] - 2026-10-03

### Fixed
- **Nine test assertions that could never fail now fail when the code they guard breaks.**
  The claim, audit-gate and auto-fix suites were read assertion by assertion, and each
  tightened one was checked by deliberately breaking the production code it is meant to guard:
  - **Claim lock (`test_claim.py`).** Case 25 claimed to test the close-race arbitration, but
    it seeded the rival claim *before* the call, so the stream lost at the cheap pre-check.
    Deleting the write-then-verify block in `claim.py` left the suite green. Case 25 is now
    named for what it tests. A new case 25b hides the rival from the first read only, so only
    the re-read after writing can settle the race. Case 4 is gone: it could only fail if
    *both* withdrawal paths broke, and each path now has its own case.
  - **Audit gate (`test_audit_gate.py`).** Three assertions are tighter:
    - "only the new one is called new" now also requires the inherited finding to be absent;
    - "a note change does not run the code suite" now also requires that a gate ran at all;
    - "a broken payload does not jail the session" no longer accepts exit 2.

### Removed
- **`KB_AUTOFIX_FORCE_VERIFY_FAIL`, a test-only switch in `auto_fix.py`.** The switch returned
  before the real post-fix gate check, so the rollback test never exercised the branch it was
  named after. Case 5 now runs a copy of `auto_fix.py` beside a stub `verify_kb.py`. The stub
  turns red exactly when the target has been fixed.
- **Hand-copied argument lists in auto-fix case 10.** The case now captures the commands
  `auto_fix.py` really builds, by swapping its `run` for a recorder, and runs each one for real.
  A list copied by hand stays green when the real call drifts.

## [1.25.1] - 2026-10-02

### Changed
- **The auto-fix template now waits for the audit in up to three 9-minute runs instead of two.**
  Counting the audit's real durations showed 63 of 72 runs finishing inside two waits and 71 inside
  three; on a morning when the scheduler fires every overdue routine at once, the remaining runs
  are the ones that would make the fixer stand down. The budget is spread over several runs rather than
  one long `--timeout`, because an agent tool call is usually capped near ten minutes and a wait
  killed mid-way is a tool error, not the clean timeout exit the step branches on.

### Added
- **A blueprint passage on a timing diagnosis that was wrong in the direction that made it fit.**
  Two missing log days had been blamed on the wait budget — the report supposedly landed ten
  seconds after the wait expired. The wait, however, had not started when the session did; it had
  succeeded with eighteen seconds to spare, and both days were a manual reboot killing a routine
  mid-run. The passage keeps the widened budget on its own evidence and records the part that
  generalises: measure the wait, not a proxy start time, and remember that a routine killed by a
  reboot leaves the same trace as one that stood down.

## [1.25.0] - 2026-09-08

### Added
- **A blueprint passage on a measure that counted in one unit and reported in another.** The
  region brief opened with the number of times a region had been touched, but it was counting every
  commit of every task that had ever touched that region — bookkeeping commits, edits to unrelated
  functions in the same file — and calling the total the region's history. Across ninety-three
  contested regions it printed **679** rows where **300** were real, inflating **85** of them, and
  on one region **three of five** commands it offered printed zero bytes when run. The passage
  rejects the cheap repair of rewording the caption: this number is what a reader uses to judge how
  contested a region is, so counting a different thing is a broken instrument rather than an
  imprecise label. It records the part that generalises — the filter reuses the *same function that
  defines the region unit everywhere else*, because a second, private definition of the unit inside
  a report drifts from the one used for pairing and no test compares them — and the boundary that
  where a region is only known at file granularity, the report stays there rather than inventing a
  sharper answer than the unit can support.

## [1.24.0] - 2026-09-07

### Added
- **A blueprint section on naming as a mechanical act.** The platform outgrew the name of its
  original component and the replacement looked like an editorial question. Two counts taken before
  the decision changed it. The name nobody had ratified was already in the writing **138 times**
  across ten or more documents — and it was the exact word §8 uses for what a harness must *not* be,
  so the vernacular had adopted the failure mode as the product name. The name that was chosen was
  three letters long: **228** occurrences of that string in the corpus, but only **39** where it
  stood as a word, meaning **189** sat inside `button`, `autonomous`, `Hearthstone` and, in a
  Vietnamese corpus, `tổng` and `tồn tại` — a rename executed by search and replace would have
  rewritten source code. A suffixed form collided **0** times and was adopted for writing while the
  short name was kept for speech. The section states the general rule: a name has two audiences and
  only one is human, the second reads it as a string and reports its verdict later as a corrupted
  find-and-replace; two counts settle it in a minute, and only while the name is still changeable.
  It also records why the reason must be stored beside the name rather than in the task history —
  the awkward form invites a future tidy-up — and marks the boundary that the physical directory
  keeps its old name while the application identity and the update channel are the two places a
  rename needs a shim and a rollback, because both fail silently and late.

## [1.23.0] - 2026-09-07

### Added
- **A blueprint section on routine prompts as deployment targets.** Seven scheduled routines each
  carried their own copy of how to reach the knowledge base, which capabilities they could use and
  what to report when one was missing — one policy with seven owners, drifting in the quietest way
  available, since nothing fails when a routine simply obeys an older edition of the rules. The
  section states the repair (prepend a fixed pointer to one shared connection contract; leave the
  task, ordering guard and notification policy under it untouched) and two lessons from performing
  the migration. The diff is the deliverable: a prompt is executed unattended at a fixed hour, so
  the migration was held to a mechanically checkable shape — the canonical block copied byte for
  byte, and every routine showing exactly four lines added and zero removed, where *zero removed* is
  the entire claim that the schedule and task survived. And count routines where they run, not where
  their files sit: the first audit script took its list from directories on disk, found nine and
  declared the migration incomplete, when only seven were registered with the scheduler and the
  other two were folders left behind by routines retired months earlier. Nothing was wrong with the
  migration; the measurement was wrong, and it failed in the direction that manufactures work. A
  plausible-looking proxy costs more than an obviously missing one, because it yields a number
  confident enough to act on. The same asymmetry bounds what such a migration may claim: prompts
  verified on disk prove the text is in place, not that a scheduler read it, so the honest closing
  note names the hour of the next real run and what to suspect first if the contract is absent
  from it.

### Changed
- Both example routine prompts (`kb-audit-daily`, `kb-autofix-daily`) now open with the shared
  bootstrap block that loads the connection contract before the routine's own task, demonstrating
  the shape the blueprint section describes.

## [1.22.0] - 2026-09-04

### Added
- **A blueprint section on questions that do not share a unit.** The second-layer inspector asks four
  things of a closed task; three are about a record and only the fourth is about a place in the code
  several records touched. Scoping every round to tasks hid that asymmetry until throughput exposed
  it — roughly 21 must-inspect tasks close per week against 3 inspected — and the obvious fix, swapping
  the unit from task to region, would have destroyed three of the four questions rather than tightening
  anything. The section states the repair (add the unit instead of replacing it; let region be the unit
  of selection and of the cross-conflict question while the record stays the unit of the dossier
  questions) and four lessons that outlive it. Keep the new unit as a way to *select*: opening a round
  by region resolves to tasks and the round still records tasks, so sealing, separation of powers,
  priority and the minutes gate needed no changes — a unit that forces every ledger to be rewritten in
  its terms should be suspected of being a rename. Print what the new unit cannot see: 30 of 87
  must-inspect tasks touch no contested region, and they get their own heading every run, because a
  refinement that quietly narrows coverage while appearing to widen throughput hides the gap inside the
  very report that motivated it. The bookkeeping problem recurs one layer down — four test-suite
  `main()` registration lists ranked top by coverage, frequency again failed to separate them (12% versus
  5.5% for a genuinely contested function), so they are declared by name with the cost stated: 98 to 85
  regions, 68 to 57 tasks covered, 19 to 30 orphans. And a prefix is not a name: excluding `def main`
  also swallowed `def main_loop` silently, which only a test caught, so a prefix must carry a terminator
  the language enforces.

## [1.21.2] - 2026-09-04

### Added
- Document rules-test isolation with a disposable vault per run, explicit checker paths, and
  mutation boundaries. Explain why restoring live data leaves concurrent readers exposed.
- Describe acceptance during invalid fixture states, interrupted checks, concurrent runs, and an
  independently validated observer that rejects source writes. This release changes documentation
  only; the generic scaffold's installed behavior is unchanged.

## [1.21.1] - 2026-09-04

### Added
- A production case study on selecting tests for a bounded hook: reverse dependencies, full-run
  fallbacks, preserving unexecuted suite baselines, and refusing to certify changing source.
  The generic scaffold still runs its full suite set; the scoped-execution change is documentation-only.

### Fixed
- Lifecycle fixtures derive future release numbers from the current source version. A fixed
  synthetic release had become older than the installed baseline, breaking update-distance and
  upgrade checks after a version bump. Insert its changelog entry ahead of the current baseline.
- Replace a production task identifier in an audit-gate usage example with a generic placeholder.

## [1.21.0] - 2026-09-04

### Added
- **A blueprint section on metrics whose entire content is a known exception.** The inspector's
  backlog counter read 43 overdue tasks, and all 43 were retroactive records the project had already
  ruled out of back-tracing on the record — arithmetically correct, substantively incoherent, and the
  only honest reader response was to stop reading the channel. The section states the repair (sort
  every closed task into classes; count only those touching a declared risk zone or those the
  classifier could not read; make every exemption print its own reason on demand; keep publishing the
  old measure beside the new one so the filter's aggressiveness stays observable) and three lessons
  that generalise past it. First, which direction a config consumer fails is a per-consumer decision
  rather than a house style: the previous section's sieve fails open because losing it costs visible
  noise, while this list must fail loud because losing it empties the backlog and turns the gate green
  with nothing inspected — a false green outranks a false red because only one of them gets
  investigated. Second, changing a measure severs its own history: old readings keep the definition
  that produced them and leave the current trend, the new baseline is the first reading under the new
  rule, and any store keyed on *when* needs *under what definition* in the key the moment definitions
  become mutable — otherwise the week of the change silently rejects the new baseline as a duplicate.
  Third, fixing the measure did not fix what the measure was for: roughly 21 must-inspect tasks close
  per week against 3 inspected, so neither option in the original three-or-five question was ever
  going to close the gap, and the instrument now reports that rate unasked.

## [1.20.12] - 2026-08-30

### Added
- **A blueprint section on catalogues that only record what you own.** Our capability catalogue held
  three rich records — the three skills the knowledge base authors, builds and deploys — and passed
  every check it had, while an inventory taken a week earlier had measured 330 capability instances
  across vendor plugin caches, a bundled catalogue, a local runtime tree, historical packages and two
  closed accounts. Nothing tied the two numbers together, so "single source of truth" had quietly
  come to mean "the parts we control". The section states the repair: give every measured thing a
  status, three of which say *not ours* (`external`, `legacy`, `blocked`), carry the instance ids each
  record was derived from, and gate on the union of those ids against the inventory so coverage is a
  number a machine can refuse. Here that is 285 records — 3 canonical, 185 external, 96 legacy, 1
  blocked — covering all 330 instances exactly once. Also records the three rules that keep such a
  catalogue honest: `blocked` must be a real row rather than an omission, since dropping a closed
  target claims completeness and guessing its contents asserts what nobody measured; descriptive
  fields for other people's software may say who owns it and where it was found but must not
  paraphrase what it does; and the rows must be generated deterministically, with an unrecognised
  lifecycle raising rather than defaulting. Closes with the mechanical side effect that looks like a
  fault — expanding the catalogue changed the registry digest and the deployment doctor reported lock
  drift, while the build's artifact generation hash stayed identical, which is what proves a
  hundredfold expansion of the descriptive layer touched none of the shipped bytes.

## [1.20.11] - 2026-08-30

### Added
- **A blueprint section on checks that straddle a non-deterministic boundary.** Whether a model
  reaches for a given skill or tool is decided anew each turn, so a pass/fail check pointed at that
  decision is a coin flip with an audit trail. Ours read two negative attempts after a patch
  release, inferred that the patch had narrowed the skill's trigger surface, and was one step from
  shipping a second patch to reverse it. The cheap deterministic measurement settled it instead:
  the skill file was byte-identical between the two releases, so no regression was mechanically
  possible — the release had touched two scripts and a marker, never the text that decides when the
  skill is chosen. Seven runs against the same build then had the same sentence loading the skill on
  one attempt and not the next, three of seven overall. The section states the three rules that
  follow: check the artifact before believing the behaviour, record the sample rather than an
  outcome ("loaded on 2 of 3", never "passed"), and re-derive the input before blaming the subject —
  our first two readings had quietly used a shortened form of the documented prompt, which is the
  broken-measurement failure arriving with no stack trace to warn you. Also records the asymmetry
  worth keeping: a negative control that fires once has proven something, a positive case that fails
  once has proven nothing.

## [1.20.10] - 2026-08-26

### Fixed
- **A green tooling mark can no longer cross Python interpreters on the same host and vault.**
  The default marker was already isolated by machine and canonical vault root, but two agents
  running different Python executables still shared it. A fully provisioned interpreter could
  therefore stamp green; a venv missing a library could later take the `--if-stale` fast path and
  skip the very run that would have exposed the broken measurement. The default filename now also
  includes a stable, non-revealing hash of the runtime identity. Explicit `--state` and
  `KB_TOOLING_STATE` remain deliberate location overrides, but the state records its interpreter
  fingerprint and becomes stale when that runtime changes.
- **Three break-the-gate assertions cover the boundary.** They model two interpreter identities
  on one host and vault, prove that their default markers differ, prove the namespace is stable
  without exposing either runtime path, and prove an explicitly shared state still reruns after an
  interpreter change. On the previous release, the separation and shared-state assertions fail;
  the complete tooling-selfcheck suite now passes 55/55.

## [1.20.9] - 2026-08-23

### Added
- **A blueprint section on why a contract only binds the sessions that go through it.** The
  allocation mechanism shipped in 1.20.8 is bypassed entirely by typing the underlying push by
  hand, and the rule "pull before you edit" on a repository checked out twice is enforced by
  nothing but memory. Both gaps had leaked three times between them, and every leak was caught by
  accident while someone verified an unrelated claim. Measured before building: zero real damage,
  zero merge commits and ten fast-forward pulls across both working copies. That weak evidence is
  what shaped the fences — each splits blocking from warning by what it can actually prove, since a
  guard that blocks legitimate work is removed by the people it annoys. The section records the
  commit-time gate's deliberate refusal to touch the network, the push-time gate's use of the ref
  values the remote advertises to the hook, and one negative result worth publishing: no
  server-side repository rule can express "a tag must arrive in the same atomic push as a branch"
  or "a tag must point at a commit reachable from the default branch", because that vocabulary is
  per-ref while the constraint is about two refs in one operation.

## [1.20.8] - 2026-08-23

### Added
- **A blueprint section on the difference between choosing a version number and being allocated
  one.** A release process can fully specify how to pick patch/minor/major and still leave unsaid
  who hands out the number. Two sessions working the same repository in one afternoon both read the
  current version from their own working copy, both picked the same successor, and the second one
  wrote a duplicate changelog heading. Nothing was lost, and the repository's metadata gate caught
  it — but only after both had written.
- **Why reading the remote is necessary and not sufficient.** Querying the remote's tags closes
  staleness; it does nothing about two sessions querying in the same second. What closes that is
  treating allocation as a claim the server grants or refuses: branch and tag pushed atomically, so
  a lost race rejects both refs before anything is visible. Pushing them separately risks the worse
  outcome — a published tag on a commit that is not on the branch, which under a never-amend rule is
  permanent debt.
- **Two consequences of the same reasoning.** The base for the next number is always the remote's
  newest tag, never a higher number found locally: that number means either an unpushed release or
  the one this session just lost, and building on it silently skips a version for a release that
  never existed. And when the remote is unreachable the tool stops instead of falling back to local
  files, because a fallback that restores the exact behaviour the mechanism prevents is worse than
  an outage.

## [1.20.7] - 2026-08-22

### Fixed
- **The section published in 1.20.6 described the wrong home for one list.** It said the generated
  files the commit-time gate watches are named in the project's declared source of counted truth;
  in the implementation they are declared at the top of the gate itself. Post-release audit caught
  the mismatch between the published account and the running system. The text now says where the
  list actually lives, why it matches on basename rather than full path, and states the weakness
  that placement leaves behind — a new generated artifact nobody adds to that list reproduces the
  original incident exactly. Published tags are not amended, so this ships as a new patch.

## [1.20.6] - 2026-08-22

### Added
- **A blueprint section on where a guard belongs: at the act, not at the artifact.** Three earlier
  sections treat mis-attribution as a reading problem — how an inspector should avoid inventing
  collisions from a history that already mixes several agents into one commit. A fourth incident
  showed the writing side: one commit, labelled with the task its session was closing, also carried
  a complete audit round opened and closed minutes earlier by a different agent on the same machine.
  Nothing was lost; the claim was simply false.
- **The same shape without agents: derived data overtaking its own source.** A catalog generated
  from the notes on disk was committed while several of those notes were still uncommitted, leaving
  the repository holding a cover for content it did not contain. The contradiction lasted seven
  minutes only because someone else committed the notes shortly after.
- **Why the tempting fix — warn in the generator — is at the wrong end.** A build over a dirty tree
  is legitimate, and a warning printed at build time has scrolled away by the time the commit is
  typed, possibly in another session. The harmful act is the commit, so the guard belongs there;
  the same reasoning rejects forbidding one filename when the radius is `git add -A` in any
  multi-stream workspace.
- **The two design choices that carry the value.** The gate blocks only on positive evidence and
  merely warns when it cannot identify the current session, because a gate that blocks legitimate
  work on a guess teaches people to remove it. And prohibition ships with an alternative — a commit
  command that stages exactly what the current stream touched — since a rule that only forbids is
  how `git add -A` won in the first place.
- **Stated limits, and one incident recorded for its shape.** The evidence ledger sees only files
  written through the agent's editing tools, claims expire after a day, and one repository still has
  one index and one HEAD — isolation was never the goal. The first real run of the new command
  printed a single output stream and so swallowed the gate's own output entirely: a guard whose
  output its caller discards is indistinguishable from one that is not installed.

## [1.20.5] - 2026-08-22

### Fixed
- **Two tasks editing different functions of the same file are no longer reported as colliding.**
  After the ledger and routine sieves, the collision detector still paired tasks whenever their
  commits touched the same path, so the project's own work-registry tool — edited by thirteen
  different tasks — produced 78 pairs on its own. That is not evidence of interference; it is
  evidence that both tasks worked in this project. The unit of comparison is now a *region*: the
  hunk heading git already computes, a function for source files and a section heading for notes.
- **Regions are named, not numbered.** Line ranges from commits months apart are not comparable,
  because the file has shifted underneath them; a function name or a section title survives that
  drift. The cost is the mirror image: renaming a function or retitling a section severs the link
  between an old task and a new one working in the same place, which file-level pairing did not do.
- **Hunks confined to a note's YAML frontmatter are discarded.** Every note edit bumps its `updated:`
  field, producing a headingless hunk at the top of the file; kept, it collapses the unit back to
  whole-file and returns the measure to its starting point. Edits to the note *body* are unaffected.
- Enabling git's builtin markdown diff driver is part of the fix, not an aside. Without it the
  heading for a note is an arbitrary preceding line — measured here, every hunk of one large note
  reported a line from inside a mermaid diagram. That attribute governs *diff* only and leaves the
  repository's line-ending policy untouched. Nothing else in the test suite reads it, so a test
  asserts the attribute file directly; losing that line would corrupt every note region while the
  suite stayed green.
- Measured on one fixed tree: 347 pairs to 254, and the work-registry tool from 78 to 31. The
  smaller global drop is the honest result — most surviving pairs share a genuine region. Footprints
  with no region data fall back to file-level pairing, so tasks closed before the project recorded
  commit ids keep their old behaviour and the change is scoped to new work.

## [1.20.4] - 2026-08-22

### Fixed
- **Files written by a scheduled routine on another machine no longer count as work a task did.**
  A synchronized vault receives routine output mid-session; a routine `git add -A` then folds those
  files into a commit labelled with the task in progress, so the task owns files nobody in that
  session opened and the collision detector pairs it with every task that ever brushed the same log.
  The ledger sieve cannot reach them: it discounts files that *every* task touches, while these three
  logs sat at 14.6%, 14.6% and 16.7% of footprints — under the 30% threshold whose lower edge is
  already pinned at 18.2% by a genuine tool. Routine-written files are now declared by name in the
  project's counted-truth rules, each entry naming the routine that produces it.
- The inspector fails open on a malformed declaration, because a measurement should not die of a
  config error, so the rules checker fails closed in its place and turns red when a declared path no
  longer exists. Without that pairing a single note rename would disable the sieve in silence.
- Stated cost: a task that genuinely rewrites one of those notes loses its pairing signal on that
  file, the same trade already accepted for ledger files. Before/after on one fixed tree reads 296
  pairs to 282; because closing the task itself moves the denominator, the durable form is the
  counterfactual — on a later tree, 352 with the sieve off against 338 with it on, the same
  difference of 14.

## [1.20.3] - 2026-08-22

### Fixed
- **Accepting audit debt in one vault can no longer silence another vault on the same machine.**
  The audit gate's default baseline was keyed only by hostname. Two vaults using the same cache
  therefore shared findings, fingerprints and `accept --why` decisions even though the baseline
  lived outside both vaults. Default state filenames now include a stable 16-hex hash of the
  canonical, filesystem-normalized vault root without exposing that path.
- Explicit `--state` and `AUDIT_GATE_STATE` paths still mean intentional sharing. Ambiguous
  hostname-only baselines are deliberately not migrated; each vault establishes a fresh baseline
  on its first run. A black-box regression runs two vaults through one cache, accepts the same
  finding in vault A, and proves vault B still blocks. The two new assertions fail on 1.20.2.

## [1.20.2] - 2026-08-22

### Fixed
- **Update delivery now reads the release surface the repository actually publishes.** The first
  lifecycle release queried GitHub Release objects, but this repository has always published
  stable versions as annotated or lightweight SemVer tags. A real API audit therefore returned
  zero Release objects alongside the full tag history, producing a false "no update" result.
  The checker now reads and paginates stable `vX.Y.Z` tags, invalidates the incompatible old cache,
  and continues to keep consent, per-vault caching and silent offline behavior.
- The fake update server now accepts only the GitHub tags route, so changing the implementation
  back to the unused Releases route makes the black-box lifecycle suite fail. The suite has 32
  assertions, including rejection of a still-fresh cache written by the faulty route.

## [1.20.1] - 2026-08-22

### Fixed
- **A commit that talks about a task is no longer a commit of that task.** 1.19.1 published the
  defect without a repair: attribution searched the whole commit message for a task identifier, so
  every dossier entry, postmortem and audit note that named a task quietly enlarged that task's
  footprint — and writing a finding down changed the very measurement being reported. Attribution
  now reads only the subject's label, everything before the first colon and at most 60 characters.
  An identifier in the label means the commit did the work; the same identifier mid-sentence or in
  the body means the commit only discusses it.
- Nothing real is lost by the narrower rule: the commit that actually closes a task is recorded in
  the work registry at closing time, so a narrative subject carrying no label still reaches the
  footprint by that route. The rule also matches the convention the history already follows, so no
  past commit was rewritten.
- Measured on one fixed tree: 321 attributed commits fall to 88 and crossing pairs from 970 to 261,
  and the task the 1.19.1 finding was about returns to the single commit that carries it. The
  counter-test the finding asked for is in place — one message naming five identifiers stays out of
  all five footprints — beside a body-mention case, a real work commit, a registry-recorded hash
  with no label, and a table of every label shape the history contains.
- The lifecycle suite no longer spells the installed base version out as a literal. It reads the
  version from `scaffold/release.json`, so a release cannot leave three assertions failing on a
  stale fixture and make a routine bump look like a lifecycle bug.

## [1.20.0] - 2026-08-22

### Added
- **A repository link can now produce a real harness, not only explain one.**
  `examples/scripts/harness.py init` creates a clean target with a user-owned `AGENTS.md`, a thin
  `CLAUDE.md` pointer, in-vault rules and gates, coordination hooks and the runnable tooling. It
  copies no demo notes, repository history or maintainer-private policy.
- `.harness/manifest.json` records the source repository, installed version and exact commit,
  a per-vault identity, and each component's source/target path, ownership, base hash and installed
  hash. A dirty source checkout is rejected rather than paired with a commit that does not describe
  its bytes.
- Consumer-side update delivery: an explicitly consented GitHub check, a 24-hour cache stored
  inside that vault, silent/non-blocking offline behavior, and an exact count of stable releases
  between the installed and latest versions.
- A two-step lifecycle: `plan` shows changelog range, migration impact, ownership decisions and
  three-way conflicts before mutation; `apply` rejects stale plans, backs up every touched path,
  runs the new gates and automatically restores the previous bytes on red. Successful upgrades
  retain the same backup as a named manual rollback handle.
- `test_harness.py` exercises two vaults on one host, consent and cache isolation, a fake newer
  release, user customization, managed-file conflicts, safe apply, manual rollback and a forced
  post-upgrade gate failure. The target's audit baseline is explicitly namespaced inside the vault,
  so installed state and ledgers are never shared merely because two vaults use one machine.
- Repository-level `AGENTS.md` is now the multi-agent contributor entrypoint; `CLAUDE.md` is a thin
  pointer to it. `scaffold/release.json` is the declarative installable source and is version-locked
  to the README badge and changelog by the release metadata gate.

### Changed
- README and the blueprint now distinguish publishing a release from delivering it to a consumer,
  and define bootstrap plus lifecycle as two control loops the harness itself must close.

## [1.19.2] - 2026-08-21

### Fixed
- **A machine is not a vault namespace.** `tooling_selfcheck.py` used one default coverage
  marker per hostname, so running the example against a second vault read the first vault's
  test names and assertion counts. It produced a loud false coverage loss; a later green run or
  `accept --reason` could also overwrite the first vault's trusted mark. The default marker now
  includes a stable hash of the canonical vault root, keeping every vault on the host isolated
  without exposing its path in the filename.
- Explicit `--state` and `KB_TOOLING_STATE` paths still mean intentional sharing. The ambiguous
  hostname-only marker is deliberately not migrated: each vault establishes a fresh baseline on
  its first run. Three black-box cases run two vaults through one cache directory; two fail on
  1.19.1 and all 52 pass with the repair.

## [1.19.1] - 2026-08-21

### Fixed
- **The figures 1.19.0 published stopped reproducing, and the reason is worth more than the
  figures.** Re-running the same comparison minutes later gives −220 and 4 new pairs, not −79 and
  141. Nothing was edited and neither reading is a mistake: **recording the finding altered its own
  input.** The inspector decides which commits belong to a task by searching commit messages for the
  task's identifier. The commit carrying the repair explained the discovery in its message — naming
  the task and the 139 pairs — so from that moment the reporting commit *is* one of that task's
  commits by the tool's own definition. The "before" scenario lost the empty footprint that produced
  the effect (zero files became four), and the gap being reported evaporated because it had been
  written about. §5 gains a section; the original figures now carry the point in the record's
  history at which they were taken.
- **The open problem this exposes, stated rather than fixed.** Every write-up, postmortem, and audit
  note that names a task quietly enlarges that task's footprint, so the foundational tasks everything
  cites accumulate files they never touched — the same false-alarm spiral the oversized-commit
  threshold was built to stop, arriving by a different road. A repair must separate *commits that did
  the work* from *commits that discuss it*, and needs a test asserting that one commit mentioning
  five tasks does not become a commit of all five. Generalised: when your analysis tool attributes
  work by scanning text you also write, your write-up is one of its inputs.

## [1.19.0] - 2026-08-21

### Added
- **What repairing the history taught, which fixing the mechanism could not.** 1.18.0 ended by
  noting that a mechanism fix never cleans the record, and that the bad rows would stay bad until
  a deliberate pass corrected them. That pass has now run — 21 rows, none guessed: 10 stated in
  the task's own write-up, 6 named by a commit message, 5 traced with `git log -S` or by matching
  claimed files against each candidate commit. §5 gains a section on the three things it surfaced.
- **The count you inherit is not the work order.** Of the 22 rows the earlier round reported, one
  was not actually wrong — its commit message named no task, which is what made it look wrong,
  while the write-up showed the hash was that task's own third commit. Patching to match the
  inherited number would have broken a correct row to satisfy a statistic.
- **A repair can make a downstream report worse — and that is not a reason to record a false
  value.** One repaired row had pointed at a *merge* commit, and `git show --name-only` lists
  nothing for a merge, so that task had an empty footprint and collided with nobody. Its true
  commit touches 20 files, and giving it that value made it collide with 139 other tasks: 139 of
  the 141 new pairs the whole repair introduced. The true value was recorded anyway; the noise is
  a defect in the pairing rule, which discounts enormous commits but not the ledger files every
  task touches.
- **A before/after comparison across time is confounded when several agents share the repository.**
  The collision report read 9,639 before and 9,632 after — apparently no effect. Another stream had
  finished a task between the two runs, adding roughly 72 pairs and masking almost all of it.
  Scored against the same set by reverting the 21 rows in memory: 9,711 to 9,632, a reduction of
  79, against a prediction of 80 made before touching anything. Prefer a scope that cannot drift
  (*the rows this change touched*) over a global total any other stream can move — and predict
  first, so a surprising result arrives as something to investigate rather than to rationalise.

## [1.18.1] - 2026-08-21

### Fixed
- **A number in 1.18.0 was carried into a sentence it did not support.** That release said *"of 36
  finished tasks carrying the field, 22 pointed at a commit belonging to a different task."* The
  measurement behind 22 asked a broader question — *does the recorded commit's message name its own
  task?* — and 22 is the right answer to that. A second audit pass asked the narrower one and split
  it: **19** are provable (the recorded hash belongs to a commit whose own message names a different
  task), while **3** point at a commit naming no task at all, where the message cannot say whose it
  is. Only 14 named their own. §5 now states both figures and, since the failure is instructive,
  says how it was caught: the writer of a finding is the wrong person to re-check it, and a second
  pass that asks the *same* question just reproduces the first answer. Corrected as a patch release
  rather than an amended tag, per the repo's own rule that a published tag is never rewritten.

## [1.18.0] - 2026-08-21

### Added
- **A record that a tool writes before the value exists.** §5 gains the case where the guess is
  not a rounding error but structural: the command that closes a unit of work also *writes* the
  registry, so it necessarily runs before the round is committed — the `HEAD` it recorded as
  "the commit carrying this change" was the previous round's, every time, on any dirty tree.
  Measured on the source system: of 36 finished tasks carrying the field, **22 pointed at a
  commit belonging to a different task**, and eight separate commits had already been spent
  hand-correcting the number afterwards. The tool detected the condition — it printed a warning
  that the tree was dirty — and wrote the false value anyway, which is the part worth naming:
  detecting that you are about to record something untrue and recording it regardless is not a
  warning, it is a guess laundered into a record.
- **Why it mattered downstream, not locally.** A second-layer inspector reads that field both as
  the "declared done" watermark and as a seed for which files a task owns; fed another task's
  commit, it attributed that task's files and reported the pair as colliding. The layer built to
  catch drift was generating false collisions — and a report that cries wolf is spent currency.
- **The three-state repair, and the fix we rejected.** Clean tree → store `HEAD`; dirty tree →
  store `pending`, the honest value; explicit override → accept a verified hash. `pending` cannot
  be abandoned because the registry gate stays red while any finished task carries it, making the
  loop `close → commit → seal → green`. Documented alongside it: the sealing step needs its own
  check (refuse a commit whose message does not name the task; validate every target before
  writing any, so a half-run cannot leave an unreconstructable state), and the tempting stricter
  rule — *refuse to close on a dirty tree* — was rejected because on a multi-agent vault the tree
  is never clean, and a guard that fires constantly gets routed around rather than obeyed.

## [1.17.0] - 2026-08-20

### Added
- **The cost of the move the blueprint spends a section recommending.** §5 argues that tooling
  belongs inside the vault and lists what that fixes; it never said what the move *creates*.
  A generator in one machine's config directory could only run there. Inside the vault, every
  machine that syncs can run it — and such a generator usually has two inputs where only one
  travels: the derived artifact it writes lives inside and is shared, while its accumulated
  state (a ledger, a cursor) is per-machine and stays outside by the same exception §5 grants.
  The tool therefore arrives on the second machine complete and its memory arrives empty.
  Finishing exactly this port, a run on the other machine would have replaced a 166-row
  performance log with the three runs that machine held — no error, no traceback, exit 0, and
  163 rows gone from the one file nobody re-reads because it is generated. This is not the
  field-for-field mismatch the section already warned about: that one shows up as a diff on
  the next sync, while this leaves nothing to notice, because the file is exactly what the
  tool meant to write.
- **`derived_write_guard.py`** — the refusal that finishes the port. Most accumulating
  generators have an unused invariant sitting right there: the record set only grows. Where it
  holds, the generator can read the count its own previous run wrote into the artifact and
  stop when this run would write fewer, which costs one read of the file it was about to
  clobber and converts silent loss into a specific, loud stop naming how many rows were at
  stake and which state file it read.
- **Three properties that decide whether such a guard survives a real morning**, each argued in
  the blueprint and asserted in the suite. It fails *closed* on a shrink but *open* on doubt — a
  missing artifact or an unparseable count line is not evidence of loss, and a guard that blocks
  whenever it cannot parse something becomes an outage the first time somebody restyles the
  template, after which it gets switched off and takes the real protection with it. Its escape
  hatch is explicit and forbidden to the routine: `--allow-shrink` has to exist because
  deliberate truncation is real, and the scheduled prompt has to be told in its own instructions
  that it may never add the flag to get past a refusal — a routine that retries with the
  override has automated the guard away, and worse, left the stop on record as handled. And the
  artifact must state its own count, which is what makes the check independent of any state the
  machine currently holds.
- **`test_derived_write_guard.py`** — 12 assertions attacking both betrayals rather than the
  happy path: letting the shrink through (including the empty-ledger case, which is the one that
  actually happens), and blocking something harmless (a first run, a restyled template, an
  ordinary growing run). It also tests the round trip rather than the regex, since the guard
  reads a number the renderer writes and a template edit that moves that line disarms it
  silently. Breaking the comparison turns 3 red; making an absent artifact report 0 instead of
  "no opinion" turns 2 more.

## [1.16.0] - 2026-08-18

### Added
- **The example gate now does the five things the blueprint says it does.** The gate
  section has grown for several releases while `examples/scripts/tooling_selfcheck.py`
  stayed at the four original properties, so the prose claimed a fifth — "measure what the
  suite did, do not ask it" — that a reader running the script would not find anywhere in
  it. Documentation that describes a mechanism the shipped code does not implement is the
  exact drift this repo argues against, and it had taken root here. The example now
  implements what it is documented as doing: it counts one line per assertion out of each
  suite's output, stores those counts in the green marker, and blocks when a later run
  measures less — with `accept --reason "..."` as the only way down, so a mark can be
  lowered but not lowered quietly.
- **A refusal for the value that has no delta.** A suite that runs green while printing no
  assertion at all is now rejected rather than counted. Its number is 0, and 0 cannot fall,
  so the coverage comparison alone would let an entire test class be deleted out of it
  without moving anything. This one deliberately has no acceptance path: lowering a mark
  concedes coverage fell for a reason, while silence means the instrument never reached
  that suite.
- **Two verdicts that separate broken code from broken measurement**, each blocking exactly
  as hard as a red suite and recording no green mark. `MISSING-LIB` when the interpreter
  running the tests lacks a library — the message names that interpreter and the install
  command for it, because the tests run under whichever `python` invoked the gate, not the
  one a reader assumes. `LOCKED-FILE` when a document a suite reads is held open by a
  desktop application. Both are **re-derived at classification time** rather than pattern-
  matched out of the error text: the lock verdict re-opens the file, and if it opens now
  the failure stays a plain failure. A fixture can print any string it likes, and the same
  exception arrives from causes a label does not cover — so the trigger is also kept narrow
  enough that an ordinary permission error is never dressed up as "close your spreadsheet".
- **The Stop hook names the cause.** Reporting "a suite is red" at a held-open document, or
  at coverage that quietly fell, is how people end up editing code that was never broken.
- The break-the-gate suite grew from 24 assertions to 53, covering each of the above plus
  the three ways the new labels could be claimed by the wrong failure.

### Fixed
- **A roll-up line was counted as one assertion on Windows.** The pattern that reads
  `PASS 7/7` from suites using bare asserts ended in an end-of-line branch that a CRLF
  stream never reaches — the `\r` sits between the digits and the line end. Such a suite
  measured 1 instead of 7 forever, which is the same blind spot the mute check exists to
  close: deleting six scenarios would not have moved the number. Only suites that happen to
  print a `·` separator were matching, so this held together on spelling rather than design.
- **The instrument no longer drifts with the shell.** Child processes now run with
  `PYTHONIOENCODING=utf-8`; previously a suite's output was decoded as UTF-8 while the
  child wrote in the platform's locale encoding, so a separator came back mangled, the
  counting pattern missed it, and the same suite scored differently depending on which
  shell launched the runner. A number that changes with the operator is not a measurement.

## [1.15.0] - 2026-08-18

### Added
- **Blueprint: point a gate at its own source of truth, not only at the world it describes.** The
  section on parsing already said to let the real parser render the verdict. That closes the
  "almost right regex" hole and not the one behind it: real parsers are lenient by specification,
  and every check you own may be aimed somewhere else entirely. Our registry gate compared one JSON
  file against the vault in both directions for months without ever inspecting the file itself, and
  two failures used the gap — an object carrying the same key twice, which `json.loads` resolves
  silently to the last one, and a whole-file reformat that the format-preserving writer was about
  to make permanent. Three consequences: check the shape of the source of truth in the same gate
  (duplicate keys at every level, the formatting contract, records marked finished with no finish
  date); never store the contract inside the artifact it governs, because one bad write can flip
  the file and its judge together; and put the check ahead of the next write, because this class
  erases its own evidence — both symptoms were gone before anyone looked, having never reached a
  commit. The section closes on what did catch it, which was not a gate but an acceptance identity:
  the byte delta of an edit must equal the bytes you meant to add. Gates catch the failure classes
  someone imagined; keep one plain identity over the artifact for the classes nobody has.

## [1.14.1] - 2026-08-17

### Changed
- **Blueprint: a verdict a gate states as fact must be re-derived, not parsed out of the failure.**
  The "distinguish broken code from broken measurement" corollary had a trap inside it that we
  walked into. Once that distinction earns its own verdict, the tempting way to detect it is to read
  the error text — but a fixture can print any string, and the same exception arrives from causes the
  label does not cover. Ours fires when a spreadsheet is open in a desktop editor; the identical
  error also comes from ordinary filesystem permissions. A text-inferred label eventually lands on
  the wrong failure, and then the gate confidently tells people to close an application that was
  never open — worse than the blunt "it is red" it replaced, because it sounds specific. The section
  now says to take the measurement again at classification time, and adds the two constraints that
  keep such a verdict honest: it must block exactly as hard as a red suite and record no green mark,
  and its trigger must stay narrow enough that unrelated failures cannot borrow it.

## [1.14.0] - 2026-08-16

### Added
- **A fifth property for the end-of-turn gate: measure what the suite did, do not ask it.** The
  section previously stopped at four, and all four are about *running* the suites. None of them
  notices when a suite still runs but has stopped checking anything. A zero exit proves nothing was
  raised, not that anything was verified — a suite that skips quietly (`if not condition: pass`), or
  that loses assertions to a careless edit, still exits zero while the gate stamps another green run
  over coverage that has evaporated. The property: have each suite print one line per assertion,
  count those lines, compare against the last green run, and treat a drop as a fact rather than an
  intent to be guessed. Deleting five cases and silently skipping five look identical from outside.
  It also names the necessary exit — a way to lower the mark *with a stated reason*, because a gate
  with no legitimate way out is a gate that gets switched off.
- **The blind spot that measurement creates, stated as a general rule.** Counting assertions catches
  a suite that *goes* quiet; it cannot see a suite that was never audible. Three of ours printed no
  assertion line at all — they used a test framework whose own spelling the runner did not read — so
  their count was zero, and zero cannot fall: an entire test class could be deleted from any of them
  without moving a number. Hence the rule that generalizes past any one runner — **a gate built on
  deltas must also refuse the value that has no delta** — and the reason it gets no acceptance path,
  unlike a coverage drop: lowering a mark concedes that coverage fell for a reason, while silence
  means the instrument never reached the suite at all.
- **Two corollaries about the instrument itself.** Separate *the code is broken* from *the
  measurement is broken*, so a suite that is red for a missing library is not reported as a coverage
  problem and nobody is sent to edit healthy code. And make the instrument deterministic before
  trusting its numbers: ours decoded child output as UTF-8 while the child wrote in the platform's
  locale encoding, so one separator came back mangled, one counting pattern missed, and a suite
  scored 10 or 1 depending on which shell had launched the runner. A suite that only passes on one
  operator's machine has not been measured.

## [1.13.1] - 2026-08-14

### Fixed
- **The two suites that delete test directories now require proof that the target belongs to
  the current run.** `test_claim.py` and `test_tooling_selfcheck.py` no longer initialize a
  vault path as `Path()` (the current directory). Every recursive deletion goes through
  `own_temp()` and `wipe()`, which accept only the exact `mkdtemp` root created by this process
  or one of its descendants, under the system temp directory and with the suite's prefix.
  This closes the same failure pattern that once turned an uninitialized test path into a
  recursive deletion of the real working directory.
- Each suite adds four break-the-fuse checks: reject the current directory, reject the system
  temp root, accept this run's root and descendants, and reject a same-prefix directory owned
  by another run. Mutation testing made `own_temp()` always return true; both suites exited 1
  and all three rejection checks failed, proving the new cases depend on the fuse.

## [1.13.0] - 2026-08-13

### Added
- **The integrity gate now validates frontmatter with a real YAML parser, and admits when it
  cannot.** `verify_kb.py` previously read note metadata only through its own lenient regex
  parser, which returns a plausible string for `summary: "the "blank page" icon"` — while
  Obsidian and every spec-compliant reader see a note with no title, no tags and no summary.
  The gate compared its own lenient reading against itself, found no contradiction, and
  printed green; in the system this repo is distilled from, two notes stayed broken that way
  for days, with the daily audit agreeing every morning because it made the same assumption.
  Validity is now decided by `yaml.safe_load` and reported as `file, line, column` so it can
  be jumped to. A note whose YAML is broken yields exactly one finding: the derived
  frontmatter checks are suppressed for it, because they read metadata that is fiction.
- `examples/scripts/test_verify_kb.py` — the break-the-gate suite this script never had. 13
  cases covering the nested-quote finding, the mirror-image valid form that must stay silent,
  tabs, non-mapping frontmatter, notes without frontmatter, a leading horizontal rule,
  `gate_ignore`, and the missing-dependency path. Verified by mutation: with the new check
  removed, 8 of the 13 fail and the broken fixture reports `clean - 0 problems`.

### Changed
- **`verify_kb.py` exit codes now distinguish "nothing found" from "could not look".** `2` means
  the run cannot certify anything — bad arguments, or a required checker unavailable. When
  PyYAML is missing the gate names it, points at `pip install pyyaml`, and exits `2` instead of
  skipping the check and printing a green line. A gate that cannot be honest about its own
  blind spots has no standing to certify anything else.
- **Dependency policy: standard library, plus exactly one documented exception.** PyYAML is now
  required by `verify_kb.py` alone; every other script remains stdlib-only. The README badge,
  the README quickstart, and `CLAUDE.md` state the exception and the rule attached to it — a
  missing dependency may never degrade quietly into a pass.
- `docs/blueprint.md` gains "Parse the format with a real parser, or your gate will lie about
  it", covering the shared-wrong-assumption failure: two checkers agreeing does not mean two
  independent measurements.

## [1.12.1] - 2026-08-13

### Fixed
- Every release entry now has its Keep a Changelog reference link. The footer had stopped at
  `1.2.1`, leaving 17 published versions from `1.3.0` through `1.12.0` as bracketed headings that
  looked like links but could not be opened. This release adds the full historical set and its own
  `1.12.1` link in newest-first order.

### Added
- `examples/scripts/test_release_metadata.py` — a zero-dependency release gate that keeps the
  README badge, newest changelog entry, and release-link definitions in lockstep. It also rejects
  duplicate entries or links, non-canonical tag URLs, orphan links, and version history that is not
  newest first.

## [1.12.0] - 2026-08-12

### Added
- **H4c reference implementation: "finish with a clean audit" becomes a rule the runtime enforces.**
  `examples/scripts/audit_gate.py` runs every checker you declare and, from a `Stop` hook, refuses
  to end the turn while something is broken. Gates are declared in JSON
  (`examples/rules/gates.example.json`), not hardcoded: each entry names a command, a parser that
  turns its output into stable finding keys (`json:<field>`, `json:checks[].list`, `lines:<regex>`,
  `exit`), and optional `paths` globs so a slow suite stays off the critical path until its files
  change. A gate that exits non-zero but yields no parsed key still produces one finding, so a
  checker whose output format drifts can never be silently downgraded to "clean".

  **The design problem this solves is not blocking — it is not blocking too much.** A guard that
  jails a session over a red lamp somebody else lit is switched off within the week. So the gate
  compares the *set of findings* against a stored baseline and blocks only on findings that are
  new. Inherited findings are printed on every run but never block, and one that genuinely is not
  yours is adopted with `accept --why "…"` — a recorded reason, not a disabled guard. Three
  guarantees keep a session out of jail: `stop_hook_active` means it blocks at most once per turn,
  every ambiguous case fails open (no vault, unreadable payload, missing command, unexpected
  exception), and `AUDIT_GATE_OFF=1` stops it outright.

  The quiet path is a vault fingerprint, so a turn that changed nothing starts no subprocess. The
  baseline lives per machine, outside the vault, for the same reason the other state files do: a
  cloud-synced folder turns a shared state file into a conflict-copy generator.

- `examples/scripts/test_audit_gate.py` — break-the-gate tests on a throwaway vault, aimed at the
  ways the guard could be *harmful*: that inherited debt does not block, that blocking does not
  write the baseline (which would grandfather the finding it just blocked on), that a failing gate
  with unreadable output still counts as failing, that a mistyped `--vault` reports an error instead
  of reporting "clean", and that the shipped default config actually runs this repo's own checkers.

- `examples/demo-vault/.kb-root` — the demo vault now carries a root marker, so the tools that
  refuse to run outside a vault root can be pointed at it. Without it the example gate config could
  not run its third gate against the fixture it ships with.

## [1.11.2] - 2026-08-12

### Added
- `CLAUDE.md` at the repo root — repo-local working notes for coding agents: which gates to run
  before committing, why an exit code must be read without a pipe, the rule that every script
  ships with the test that tries to break it, and the release rules (badge equals the newest
  changelog entry, annotated tags, published tags never amended). A session opened directly in a
  clone of this repository previously loaded no working rules at all.

  Scoped to this repository on purpose. It is **not** a copy of the maintainer's vault rules, so
  it cannot drift into a second source of truth for them and cannot point an agent at tooling
  that does not exist here. It also ships **no** agent hooks or `.claude/` configuration: a
  reference repository should not hand out settings that run commands on a cloner's machine.

## [1.11.1] - 2026-08-09

### Fixed
- The integrity gate now ignores wikilinks, embeds, and headings shown inside inline code or
  fenced code blocks. Documentation examples no longer become false broken-link reports or hide
  genuinely orphaned media. A hostile fixture in the clean demo vault covers single- and
  multi-backtick inline spans plus a four-backtick fence containing a shorter fence; prose after
  the fence is still scanned normally.

## [1.11.0] - 2026-08-09

### Added
- **H3 reference implementation: retrieval signals now become a reviewable worklist.**
  `examples/scripts/worklist.py` consumes one already-measured insight snapshot and emits
  deterministic proposals with a stable `H3-*` ID, priority, exact source/target, and the evidence
  that triggered each action. It covers unseen or unindexed notes, repeated reads, long retrieval
  routes, and high-margin scope-leakage candidates.
- The safety boundary is machine-readable: every result is `proposal_only`, `auto_apply` is always
  false, and every item requires review. The generator does not recompute sensors, guess a target
  across areas, or edit/link/move/merge a note.
- `examples/scripts/test_worklist.py` breaks the contract around thresholds, route grouping,
  stable IDs, truncation, input immutability, and the CLI's write boundary.

### Changed
- Blueprint H3 now records the shipped design and acceptance criterion; README adds the artifact,
  quickstart command, and the distinction between a proposal generator and an auto-fixer.

## [1.10.0] - 2026-08-05

### Added
- **Blueprint §5: "Measure the curve, not the snapshot."** An agent-maintained knowledge base does
  not fail abruptly, it degrades — notes accumulate, new ones compete with old ones for the same
  query, the folder a fact lives in slowly stops matching what the fact is about. Every step looks
  fine, which is precisely why one measurement cannot find it.

  Most projects already own the instruments and are using them on the wrong axis. Ours did: a
  retrieval self-test last run at 74 notes, a graph-health report last run at 144, a cost log
  measuring per scheduled job rather than per unit of store. Three readings, three weeks, three
  scales, and no way to answer the only question that matters — is this getting better or worse as
  it grows?

  The section gives the four properties that separate a curve from a log: **size on the x-axis**, not
  time ("cost rose between 74 and 163 notes" is actionable; "cost rose in August" invites excuses);
  **show the delta**, because absolute numbers sit inside their thresholds for a long time while
  drifting toward them; **record the bad runs**, since a curve written only when the gate is green
  documents nothing; and **missing is not zero** — backfilled or unavailable cells must render as
  unknown, because a fabricated cell poisons every comparison drawn across it.

  Plus two traps: import the existing metric function rather than reimplementing the calculation
  (two tools counting the same store and disagreeing is a failure this project has hit repeatedly,
  and it is worst when the two numbers coincide by accident), and resist gating on the curve the
  moment you have it — the curve is evidence; choosing the threshold that turns evidence into a
  refusal is a judgement that belongs to a person.

  The framing is credited, not ours: Zhou et al., *Filesystem-Based Memory for LLM Agents*
  (arXiv:2607.26637), which measures quality, cost and store health as functions of store size rather
  than at a point, and finds that organised stores roughly halve retrieval cost on large material
  while answer quality barely moves — *"quality benchmarks remain largely blind to shape."* Hence the
  headline column is cost, with quality beside it rather than in front of it.

## [1.9.0] - 2026-08-05

### Added
- **Blueprint §5: "A test that breaks a real document must be able to put it back — or shout."**
  Contract-breaking tests are the ones worth having, and the tempting way to write them — corrupt the
  *real* document, assert the checker goes red, restore in `finally` — makes the test a process that
  deliberately writes wrong data into the source of truth, with one ordinary `try/finally` standing
  between that and a corrupted vault.

  `finally` is not a guarantee. On a synced folder it fails for a boring reason: the file is locked
  by the sync client or an open editor. The restore raises, the run continues, the document stays
  wrong. This happened twice in the source project; the second time the suite lowered a tag count by
  one *inside the rules document itself* and left it there, while every visible signal stayed
  plausible — the same two suites red they had been for days. Nothing reported that the constitution
  had been edited.

  The section gives the two ways out in order: **sandbox** the fixture vault and break the copy —
  which is what this repo's `test_auto_fix.py` already does, and why the repo never had this bug — or,
  when the test must exercise real production data, **guard** it: snapshot to disk outside the vault
  before breaking anything, restore atomically with a retry that outlives a sync pause, then verify
  byte-for-byte at the end and be loud plus non-zero if anything still differs. Plus the cascade trap:
  build each case from the snapshot, never from what is currently on disk, or one failed restore
  silently becomes the "original" for every case that follows.

  Generalised: *a mechanism that writes must be judged by what happens when its cleanup fails, not by
  what happens when it succeeds.* The H2 auto-fixer earns its keep through its refusals; a destructive
  test earns its keep through its restore path. Both are only as good as the path nobody watches.

## [1.8.1] - 2026-08-04

### Fixed
- **One of the tests shipped in 1.8.0 could not tell the two behaviours apart.** The case asserting
  that drift is attributed to the right marker only looked for `DRIFT 'subset_count'` in the output —
  and the *previous* whole-line scan reports that same claim too, just against a number the marker
  does not own. It passed before and after the change, which makes it decoration.

  Caught by running every new case against the old behaviour, which is the check that 1.8.0's own
  notes claimed for it. The expectation now pins the number: `document says 4, source of truth says
  5`. Both cases in the pair now fail on the old checker and pass on the new one.

  The demo vault's counts are read from `--show` rather than written into the test, for the same
  reason the tool exists: a number copied out of its source drifts away from it.

## [1.8.0] - 2026-08-04

### Fixed
- **A marker now owns the text before it, so a number belongs to exactly one claim.** The drift
  checker matched each claim's patterns across the whole line and took the first hit, so a line
  carrying two markers of the same unit handed *both* of them the leftmost number. The consequences
  went in two directions and the second one is the reason this needed fixing at the sensor:

  - the report named the wrong token — it said "document says 16" about a marker whose number,
    plainly visible to a human, was 7;
  - `auto_fix.py` then planned two rewrites at one column and had to refuse the line entirely.
    A rule appeared in the README to protect the tool from itself: *at most one marker per unit per
    line.* Rules that exist because a sensor is ambiguous tend to outlive anyone's memory of why.

  `check_rules_drift.marker_segments()` now cuts the line at the markers and reads each number in
  the segment running from the previous marker up to this one. A line with a single numeric marker
  still reads the whole line, so no existing document changes behaviour and nobody has to move a
  marker to sit right after its number.

- **`auto_fix.owned_window()` keeps the fixer inside the same boundary.** Making only the checker
  position-aware would have opened a quieter hole: when two markers on a line carry numbers that are
  *already equal*, exactly one fix is planned, nothing overlaps, and `drop_ambiguous` — the guard
  built for this family of bugs — never sees it. A fixer re-searching the whole line would then
  rewrite the leftmost match, which is the number that was already correct, and leave the wrong one
  standing. Test `9b` is that case; it fails on the previous fixer.

  `drop_ambiguous` stays as a last-resort invariant (disjoint segments mean two valid fixes can no
  longer overlap) with test `9c` calling it directly, because a guard nothing can trigger is a guard
  nobody notices breaking.

- Tests: two cases in `test_drift_check.py` (both numbers right ⇒ no false alarm; second number
  wrong ⇒ the drift is reported against the number that marker owns) and three in `test_auto_fix.py`
  (`9`, `9b`, `9c`). Each new case was **run against the old behaviour first and observed to fail** —
  a case that passes both before and after proves nothing.

## [1.7.1] - 2026-08-04

### Added
- **Seven diagrams.** The repo explained a control loop entirely in prose, which is a strange thing
  for a document whose central claim is that one edge — the one that comes *back* — separates a
  cockpit from a harness. Mermaid, so the diagrams stay diffable text with no binary assets and no
  build step, consistent with the zero-dependency rule everywhere else here.

  - `README.md`: the closed loop itself, and a map of how the shipped artifacts run on an ordinary
    morning (which script is a sensor, which one is allowed to write, where the guard sits).
  - `blueprint.md` §4: open loop vs. closed loop side by side — the point being that judgment stays
    with the human in *both*; closing the loop only removes the cases where there was no decision
    to make.
  - §5: the single source of truth, the marked restatements, the drift checker, and the fix path
    that feeds back into it.
  - §6 H2: the auto-fixer as a flowchart, drawn so that every refusal is visible — held file,
    failed snapshot, disagreeing sources, red gate — because the refusals are the design.
  - §6 H4: a sequence diagram of two streams racing for one file and the hook returning exit 2.
  - §6 H4b: the incident as a timeline (who read what, at what second, while the audit was still
    writing), plus the repaired chain showing that each of the three timeouts has a *different*
    correct answer.

  Labels avoid `<b>`/`<i>`; renderers that sanitise HTML in node labels would otherwise print the
  tags as literal text. `<br/>` is handled in every mode and is the only markup used.

## [1.7.0] - 2026-08-04

### Added
- **`routine_guard.py` — the order between scheduled routines, as a mechanism (H4b).** H4 keeps two
  writers off one file; this is the other half of the same problem. Daily routines have a real
  dependency order (the audit writes a report, the fixer consumes it, the log routine reads the
  session transcripts of both), and the only thing enforcing it was the gap between cron times.
  That is an assumption about the environment, not a guardrail.

  Ours slipped: the agent app sat closed past every scheduled slot and was reopened mid-morning, so
  the scheduler fired **all five overdue routines within two minutes**, in an order unrelated to
  their cron times. The fixer read the audit report four minutes *before* the audit wrote it, froze
  a four-day-old snapshot into the handling log and filed a work item on a false premise; the
  performance log started one second after the audit, scanned a transcript still being written, and
  recorded "9s / 149K tokens" for a run that actually took 6m08s / 6.1M — a number that then
  travelled as evidence. Every routine reported success.

  `wait-report` blocks until the audit report carries today's date; `wait-quiet` blocks until no
  other scheduled run has written to its transcript for `--idle` seconds; `status` prints both.
  Waiting on **data** rather than on a lock is deliberate: a lock needs the upstream routine to
  cooperate with begin/end, and a routine that dies mid-run leaves an orphan lock you then need
  another mechanism to expire. It also means only downstream ever waits — the chain is acyclic, so
  deadlock is impossible by construction.

  Fail-open and fail-closed point in opposite directions on purpose. Unreadable sessions directory
  → proceed (jailing the logger is worse than one row that heals on the next run). Unreadable
  report → stand down (proceeding without knowing whether the upstream stage ran is exactly how the
  wrong conclusion got written).
- `test_routine_guard.py`: 13 break-the-wait cases against a throwaway report and a fake sessions
  directory — stale report must time out rather than pass, a report that appears mid-wait must be
  picked up (and must really have waited), missing report fails closed, a report dated tomorrow
  fails closed, a human's interactive session is never mistaken for a routine, and the logger never
  waits on itself. One case pins an invariant instead of a comment: the guard's idle threshold must
  stay above the in-flight threshold of whatever reads those transcripts, or the guard says "all
  quiet, go" while the reader still skips that session and the row vanishes for a day.

### Changed
- `blueprint.md` §6: new **H4b** section — the incident, why spreading cron times further apart is
  not the fix, why scheduler jitter had already been truncating one row every single morning
  (fixer at ~08:30, logger at ~08:31, fixer runs 3–4 minutes), and the generalisable lesson: **a
  truncated measurement is more dangerous than a missing one** — a missing row announces itself,
  while a row carrying a session id, a token count and a timestamp looks exactly like a fact.
- `kb-autofix-daily.SKILL.md`: a step 0 that waits for today's report, and standing down when it
  never arrives. The previous instruction — log the entry anyway, noting the report is stale — is
  what turned one skipped beat into a confident wrong diagnosis, so it is gone.
- `kb-audit-daily.SKILL.md`: states that it waits for nobody, and why adding a wait there would
  create the one cycle this design does not have.

## [1.6.3] - 2026-07-31

### Fixed
- **Two tools that are supposed to agree counted the same vault differently.**
  `generate_catalog.py` has always excluded `attachments/` — a note's supporting files are not
  themselves notes — but `check_rules_drift.py` only excluded what the rules file named, and the
  example rules did not name it. Point both at one vault and they disagreed on the note count by
  exactly the number of stray `.md` files sitting in `attachments/`. In the private vault this
  mirrors, that was one scratch file whose own first line said it was not a note, and it took a
  routine run reporting two different totals to notice.

  The disagreement is worse than either answer being wrong. A count that two tools derive
  independently is the kind of fact people stop checking, so the drift checker was quietly
  measuring a different vault than the catalog while both printed something confident.

  `attachments` is now in the checker's built-in default (so a rules file that omits `scan` is
  safe) *and* in `rules.example.json` (so a rules file copied from the example is safe). An
  explicit `scan.exclude_dirs` still wins — configuration you wrote is not overridden.

### Added
- `test_drift_check.py`: a **pair** of cases for the above. One drops a scratch `.md` under
  `attachments/` and demands silence; the other drops the same file one directory up and demands
  the checker object. The second exists because the first alone cannot tell "correctly ignored"
  apart from "never looked" — a passing test that would pass just as happily against a checker
  that does nothing is not evidence.

## [1.6.2] - 2026-07-28

### Added
- `test_auto_fix.py` case 10: **every companion tool is invoked in a shape that tool accepts.**
  The bug behind it, found in the private implementation this repo mirrors: a companion built on
  argparse *subparsers* wants its global flags before the subcommand, and putting them after
  returns exit 2. A caller that reads "non-zero" as "gate red" then refuses to do any work, every
  run, while printing a sentence that sounds like caution. Nine existing cases missed it because
  every one of them disabled that gate for speed - **a path the tests always switch off is a path
  nobody has ever run.** The case treats exit 0 and 1 as fine and exit 2 (or "unrecognized
  arguments") as the failure, so it catches the whole class rather than one flag order.

## [1.6.1] - 2026-07-28

An independent review of 1.6.0, run the same day, found three defects in the fixer. All three
share a shape worth naming: each one only shows up on input the happy path never produces, which
is exactly what a break-the-contract suite is for. Each fix ships with the case that would have
caught it.

### Fixed
- **CRLF files were silently rewritten to LF.** The fixer read notes with Python's default text
  mode, which normalises line endings on the way in; writing back turned a one-token fix into a
  whole-file rewrite. On a synced vault every other machine sees "the entire document changed".
  Reads are now raw (`newline=""`). New case 8 asserts a CRLF file is still CRLF, comparing bytes —
  a test that compares decoded strings cannot see this bug at all.
- **The lock was consulted, not held.** The fixer asked `claim.py` whether a file was free and then
  wrote — an answer that is stale the moment it is given, since shell writes never pass through the
  hook. It now `take`s every target, releases in a `finally`, and if any file cannot be taken it
  releases what it holds and defers the whole run. It also uses its own stream id instead of
  borrowing the caller's, because ending a run with `release --all` on a session's stream would
  drop claims that session holds for unrelated work.
- **Two claims pointing at the same number corrupted the line.** When one line carries two markers
  of the same unit, the checker hands both claims the leftmost number, so the fixer planned two
  different values for one token; re-locating after each write then landed on the number it had
  just written. Fixes are now applied by recorded column, right to left, with the token verified at
  that offset — and a line where two fixes overlap is **refused entirely** with a reason, rather
  than half-applied and rolled back (which would also discard good fixes in other files). New case
  9 covers it.

### Changed
- README and blueprint state the sensor-level limit plainly: one marker per unit per line. The
  ambiguity starts in the drift checker's report, not in the fixer, and the honest fix there is to
  attribute numbers by marker position — noted as follow-up work rather than papered over.

## [1.6.0] - 2026-07-28

### Added
- `examples/scripts/auto_fix.py`: the **correction stage** of the loop — roadmap item **H2**, and the
  first script here that writes to your notes. It opens exactly one class: a number on a line
  carrying a marker, where the marker names the claim and the rules file supplies the value, so the
  fixer never has to understand the sentence it edits. Two independent sources must agree (the
  checker's `X -> Y` and the fixer's own re-read of that line) or the fix is skipped with a reason;
  every touched file is backed up first; both gates re-run afterwards and a red one restores the
  whole run and exits non-zero. Incomplete enumerations, removed markers and anything semantic stay
  in the report on purpose.
- `examples/scripts/test_auto_fix.py`: 9 break-the-fixer cases — a dry run that writes nothing, a
  fix that lands on exactly the original bytes, a second run that is a no-op, a number spelled out
  in words that must be skipped rather than guessed, files outside the rules registry left
  untouched, manual rollback, and the one that makes the rest believable: a forced red gate after
  the fix, which must roll everything back and exit 1.
- `examples/routines/kb-autofix-daily.SKILL.md`: template for the scheduled run that follows the
  read-only audit — exit-code handling per case, a single-file write boundary, and the log
  discipline (copy numbers verbatim, never claim a task is done unverified, log clean days too).

### Changed
- Blueprint H2 gained its reference-implementation section: why one class first, why two sources
  must agree, why the gate decides whether a fix counts, and why the refusals are part of the
  contract rather than gaps. Acceptance criterion "at least one class of mechanical error is
  auto-fixed" is now ticked, with the rollback path exercised by a test rather than asserted.
- README documents the fixer as the deliberately narrowest script in the repo, and pairs it with
  the per-file lock: a file another stream holds defers the run instead of racing it.

## [1.5.0] - 2026-07-26

### Added
- `examples/scripts/tooling_selfcheck.py`: **the gate that runs the gates**. Once the checkers live
  inside the vault, their test suites need someone to run them — and "whoever remembers" is
  documentation, not a gate. This runner **discovers** every `*/attachments/test_*.py` (no
  hand-maintained list, which is the same failure mode one level up) and a `Stop` hook calls it at
  the end of each turn: nothing changed → it exits in ~0.2s; tooling changed and a suite is red →
  exit 2, blocking the turn until it is fixed.
- `examples/scripts/test_tooling_selfcheck.py`: 20 break-the-gate cases — discovery scope, real
  execution, the stale marker, timeouts, the `Stop` hook blocking and refusing to block twice, the
  kill switch, and the one that matters most: a mistyped `--vault` must not report a false green.
- Hook example gained the `Stop` entry, and `examples/hooks/README.md` now documents all three legs
  it wires: observability (logging), coordination (the claim lock), verification (the tooling gate).

### Changed
- Blueprint §5 gained **"A gate nobody runs is not a gate"**: why an unrun suite fails silently
  rather than loudly, the four properties that make an automatic gate survivable (discover the
  suite, do nothing when nothing changed, never record success on a red run, fail open and never
  trap a session), and the false-green bug that made the last one concrete — the dangerous failure
  mode of a gate is not a false alarm, it is quiet reassurance.

## [1.4.0] - 2026-07-26

### Added
- `examples/scripts/claim.py`: a **mechanical per-file lock** for knowledge bases that more than one
  agent session writes to — the reference implementation of roadmap item **H4**. A `PreToolUse` hook
  claims a file before the write and exits 2 (blocking the tool call) when another live stream holds
  it, with a message naming the holder and the ways out. Free files are claimed silently, so a
  single agent never notices the lock.
- `examples/scripts/test_claim.py`: 25 break-the-lock cases proving it blocks when it should
  (contention, hook path, role reversal after a takeover, close races) and stays out of the way when
  it shouldn't (renewals, other files, read tools, its own state directory, files outside the vault,
  malformed payloads, no session id, the kill switch).
- Hook example gained the `PreToolUse` and `SessionEnd` entries, and `examples/hooks/README.md` now
  documents both legs — logging (async, cannot deny) and the claim lock (synchronous, blocking) —
  including a copy-pasteable way to watch the lock refuse a write before trusting it in a session.

### Changed
- Blueprint §6 H4 is no longer a sketch: it states the four decisions the implementation rests on
  (one claim file per stream so a synced folder cannot produce conflict copies; the earliest claim
  wins so conflicts resolve from data rather than write order; silence when working alone; fail
  open), and the two limits worth saying out loud — cross-machine safety is bounded by file-sync
  latency, and only the agent's file tools pass through the hook.

## [1.3.0] - 2026-07-25

### Added
- Blueprint §5: **"The tooling has to live in the vault, not beside it"** - why generators and
  checkers kept in per-machine config break self-sufficiency, become a drift source of their own,
  and land in the audit's blind spot; what may legitimately stay outside (secrets, large binaries,
  per-machine paths); the scaling argument for teams; the clean-machine test; and the migration
  caveat that a ported generator must match the previous output field for field.
- `generate_catalog.py --check`: writes nothing and exits 1 when the catalog on disk no longer
  matches the vault, so a stale catalog fails a scheduled job instead of silently degrading
  retrieval. Detection stays separate from correction.
- Daily audit routine gained a step that runs the catalog gate, and treats "the script is missing on
  this machine" as the finding itself.
- `.gitattributes` pinning `eol=lf`, so a clone on a machine with `core.autocrlf=true` cannot
  silently rewrite every line — the same per-machine drift the blueprint argues against, applied
  to this repository itself.

## [1.2.1] - 2026-07-25

### Changed
- Provenance lines in the README and blueprint now date the snapshot to the release that
  introduced the drift checker, so the "reflects a real working system as of" claim is accurate.

## [1.2.0] - 2026-07-25

### Added
- `check_rules_drift.py`: a working implementation of H1's detection half. Documents keep the
  numbers readers want, but each restating line carries a marker comment
  (`<!-- rules:tag_count -->`); the checker compares every marked claim with the single source of
  truth and exits 1 with a `file:line` on drift. Deleting a marker is itself an error, so drift
  cannot hide by removing the evidence.
- `test_drift_check.py`: break-the-gate tests — six cases (wrong count, vocabulary extended,
  marker deleted, index removed from the filesystem, registered document missing) run against a
  temporary copy of the demo vault, so the working tree is never modified.
- `rules.example.json`: a `documents` block — marker prefix, claim types with their read patterns,
  the registry of consuming documents, retired tags, and noise-control heuristics for the sweep
  over unmarked numbers.
- `demo-vault`: an `Ops/Vault Rules` note that restates the vocabulary, areas and index count with
  markers, so the drift checker runs against something real out of the box.

### Changed
- Blueprint section 5 now covers the marker pattern explicitly: documents may *show* the numbers,
  they may not *own* them — plus why detection stays separate from correction (the H2 precondition).
- H1 in the roadmap is marked as having a reference implementation, not just a recommendation.
- README: quickstart gained the drift check and an explanation of the demo's expected warnings.
- Daily-audit routine template now runs the drift check as a command instead of asking the agent to
  compare rule documents by eye, and tells it to register new claims rather than re-report them.

## [1.1.0] - 2026-07-24

### Added
- `verify_kb.py`: broken-anchor check for `[[Note#Heading]]` wikilinks.
- Provenance line in the README and blueprint that dates the snapshot.
- This changelog and a version badge — the project now follows explicit release versioning.

### Changed
- Blueprint kept evergreen: the tag/index drift figures are now framed as illustrative
  examples, and the scorecard no longer states pegged percentages.
- Example hook matcher now includes `NotebookEdit`, matching a complete edit-tool set.

## [1.0.0] - 2026-07-24

### Added
- Initial release: the self-operating knowledge-base "harness" blueprint (`docs/blueprint.md`)
  — closed-loop definition, 7-property scorecard, loop diagnosis, roadmap, and acceptance criteria.
- Reference artifacts (`examples/`): single-source-of-truth rules, an integrity gate
  (`verify_kb.py`), a triage catalog generator, an activity-logging hook, a daily-audit
  routine template, and a runnable demo vault.
- MIT license.

[1.32.9]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.9
[1.32.8]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.8
[1.32.7]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.7
[1.32.6]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.6
[1.32.5]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.5
[1.32.4]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.4
[1.32.3]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.3
[1.32.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.2
[1.32.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.1
[1.32.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.32.0
[1.31.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.31.1
[1.31.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.31.0
[1.30.5]: https://github.com/chuong1224/harness-kb/releases/tag/v1.30.5
[1.30.4]: https://github.com/chuong1224/harness-kb/releases/tag/v1.30.4
[1.30.3]: https://github.com/chuong1224/harness-kb/releases/tag/v1.30.3
[1.30.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.30.2
[1.30.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.30.1
[1.30.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.30.0
[1.29.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.29.0
[1.28.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.28.0
[1.27.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.27.0
[1.26.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.26.1
[1.26.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.26.0
[1.25.6]: https://github.com/chuong1224/harness-kb/releases/tag/v1.25.6
[1.25.5]: https://github.com/chuong1224/harness-kb/releases/tag/v1.25.5
[1.25.4]: https://github.com/chuong1224/harness-kb/releases/tag/v1.25.4
[1.25.3]: https://github.com/chuong1224/harness-kb/releases/tag/v1.25.3
[1.25.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.25.2
[1.25.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.25.1
[1.25.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.25.0
[1.24.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.24.0
[1.23.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.23.0
[1.22.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.22.0
[1.21.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.21.2
[1.21.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.21.1
[1.21.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.21.0
[1.20.12]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.12
[1.20.11]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.11
[1.20.10]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.10
[1.20.9]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.9
[1.20.8]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.8
[1.20.7]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.7
[1.20.6]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.6
[1.20.5]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.5
[1.20.4]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.4
[1.20.3]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.3
[1.20.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.2
[1.20.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.1
[1.20.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.20.0
[1.19.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.19.2
[1.19.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.19.1
[1.19.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.19.0
[1.18.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.18.1
[1.18.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.18.0
[1.17.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.17.0
[1.16.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.16.0
[1.15.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.15.0
[1.14.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.14.1
[1.14.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.14.0
[1.13.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.13.1
[1.13.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.13.0
[1.12.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.12.1
[1.12.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.12.0
[1.11.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.11.2
[1.11.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.11.1
[1.11.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.11.0
[1.10.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.10.0
[1.9.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.9.0
[1.8.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.8.1
[1.8.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.8.0
[1.7.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.7.1
[1.7.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.7.0
[1.6.3]: https://github.com/chuong1224/harness-kb/releases/tag/v1.6.3
[1.6.2]: https://github.com/chuong1224/harness-kb/releases/tag/v1.6.2
[1.6.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.6.1
[1.6.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.6.0
[1.5.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.5.0
[1.4.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.4.0
[1.3.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.3.0
[1.2.1]: https://github.com/chuong1224/harness-kb/releases/tag/v1.2.1
[1.2.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.2.0
[1.1.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.1.0
[1.0.0]: https://github.com/chuong1224/harness-kb/releases/tag/v1.0.0
