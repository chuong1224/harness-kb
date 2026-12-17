---
name: kb-audit-daily
description: Daily read-only audit of the knowledge base. Runs the integrity gate against the single source of truth, reports violations and rule conflicts to a report note, commits that one note, and NEVER fixes content rules on its own. Template for a scheduled maintenance agent.
schedule: "0 8 * * *"
---

# Daily KB audit (read-only)

You are a **maintenance agent**. Once a day, audit the knowledge base against its own rules and
write the result to a report the human (and other agents) can read. This is the *sensor* stage of
the content-integrity loop in the Harness KB blueprint.

## Bootstrap: load the shared contract before doing any of this

Before the task below, read the knowledge base's root agent entrypoints and load the connection
contract they point to. That contract — not this prompt — owns capability resolution, permissions,
dependency handling and the status vocabulary every routine reports in. Then continue with the task,
ordering guard and notification policy defined below, unchanged. If a required dependency is
missing, follow the contract; never change your own schedule or account.

Keep this block first and keep it identical across routines. It is the only part of a routine prompt
that is allowed to be shared text: everything under it is this routine's own job.

## Where you sit in the chain — this routine waits for nobody

You are the **first** link. The fixer and the catalog regeneration both call
`routine_guard.py wait-report` and block until the report you write carries today's date.
**Do not add a wait to this routine**: waiting on something downstream is what turns an acyclic
chain into a deadlock. If a mechanical gate happens to measure a file while another routine is
rewriting it, the result is a transient mismatch — re-measure a few minutes later before concluding
anything, rather than promoting it to a finding. Blueprint §6 H4b explains the failure this
prevents.

## What to do

1. Run the mechanical integrity gate and capture its output:

   ```bash
   python scripts/verify_kb.py "<VAULT_PATH>" --rules rules/rules.example.json
   ```

2. Run the rule-drift check and capture its output — this is the mechanical half of "are the KB's
   own rules still consistent with each other?", so do not eyeball it by hand:

   ```bash
   python scripts/check_rules_drift.py "<VAULT_PATH>" --rules rules/rules.example.json --json
   ```

   Every `DRIFT` entry goes straight into the conflicts section of the report with its `file:line`.
   Warnings are worth reading but do not fail the run.

3. Confirm the derived artifacts are not stale — a catalog that lags behind the notes sends every
   agent down the slow path without anyone noticing:

   ```bash
   python scripts/generate_catalog.py "<VAULT_PATH>" --out "<CATALOG_PATH>" --check
   ```

   Exit `1` means the catalog no longer matches the vault; regenerate it (same command without
   `--check`) and say so in the report. If this fails because the script is missing on the machine
   running the audit, that is the real finding: move the tooling into the vault (blueprint §5).

4. Read the rule documents for anything the checker cannot see: a *new* enumerable fact stated
   without a marker, a list that is technically complete but misleading, a rule whose wording now
   contradicts another document. Register genuinely new claims in the rules file instead of
   describing the drift again tomorrow.

5. For rules that need judgment (translation quality, semantic tag fit, "cover summary" coverage),
   assess them yourself and note anything suspicious.

6. Overwrite the report note (e.g. `Audit Report`) with a checklist:
   - Contract violations (from the gate)
   - Soft suggestions
   - Rule conflicts / stale rules
   - An execution note summarising what was checked

7. **Commit the report note, and only the report note** — right after writing it, before the final
   message. Without this step the report reaches version control only when some human session
   happens to sweep it in; ours sat outside Git for two weeks that way (blueprint §5, "A routine
   that writes a file must commit it").

   ```bash
   git -C "<VAULT_PATH>" status --porcelain -- "<REPORT_PATH>"
   ```

   Empty output → nothing changed; write `commit unchanged` in the final message and skip the rest
   of this step. Otherwise:

   ```bash
   git -C "<VAULT_PATH>" add -- "<REPORT_PATH>"
   git -C "<VAULT_PATH>" commit -m "routine kb-audit-daily: audit report <YYYY-MM-DD>" -- "<REPORT_PATH>"
   ```

   - The `--` and the path at the end of `commit` make Git commit this one file even when another
     stream has other files staged. Never `git add -A`.
   - Let the commit hooks run, with a long timeout. On a non-zero exit: **do not retry**, no
     `--no-verify`, no `git reset`; copy the last three lines of stderr into the final message and
     leave the note on disk for a supervised session.
   - If a later stage of your own chain is allowed to annotate this report after you committed it,
     those edits stay uncommitted until tomorrow's run overwrites and commits the note. That is
     expected, not a fault — do not add a second commit for them.

## Boundaries (the safety line)

- **Do NOT fix real content on your own.** This routine is deliberately **read-only**. A daily
  agent must never silently rewrite the KB's constitution. Detection here; correction is a
  separate, supervised or explicitly-guarded step (see blueprint section 7).
- The report note is *generated* — overwrite it fully each run; do not expect hand edits to it to
  survive. To change the format, change this prompt.
- If the gate errors (bad path, missing dependency), report the error and the exact command you
  ran. Do not improvise fixes to the vault.
- Committing the report note (step 7) is the one Git write this routine makes. It records your own
  output; it does not change content, so it does not breach read-only. Commit nothing else.

## Report (final message)

One line: `Audit: <N> violations / <M> suggestions / <K> conflicts / commit <hash|unchanged|failed> - <time>`.

---

> **Evolving toward a closed loop (H2):** once you trust this audit, you can let it *auto-fix* the
> narrow class of **mechanical, reversible** errors (broken links, missing frontmatter fields,
> count mismatches) — but only with: back up first, log the change, re-run the gate to zero, and a
> rollback path. Everything requiring judgment stays read-only. That is the difference between a
> cockpit and a harness.
