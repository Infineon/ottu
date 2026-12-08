---
name: review-docs-consistency
description: "Review whether the documentation (docs/, README.md, docstrings) still matches the code changes of the current branch or working tree, and fix the stale, missing or contradictory parts. Use when the user asks to check, review, verify or update documentation after a change, to keep docs consistent with code, or before a commit or PR."
argument-hint: 'Optional: git range, file, or feature to review (defaults to the working tree and the commits of the branch)'
user-invocable: true
---

# Review Documentation Consistency

Compares what the code change does with what the documentation says, then fixes the documentation so both agree. Produces a short findings list, minimal documentation edits, and a clean docs build.

## When to Use

- A change alters anything a user can see: CLI options, config or backend keys, defaults, placeholders, statuses, console output, result files, exit codes, error messages
- A change renames, moves or removes a public module, class, or function that the docs mention
- Before a commit or PR, to confirm the docs were not left behind

## Procedure

### 1. Identify the change
- Use the user's argument if given. Otherwise combine:
  - `git --no-pager diff` and `git --no-pager diff --cached` for uncommitted work
  - `git --no-pager log --oneline main..HEAD` and `git --no-pager diff main...HEAD` for commits of the branch
- Ignore untracked scratch files and unrelated diffs (sandbox tests, vendored directories).
- Read the changed code and its tests. Never infer behavior from a commit message or a guessed signature.

### 2. List the documentable facts
From the diff, write down every fact a reader could depend on, each with its old and new form:
- CLI flags, arguments, defaults, exit codes
- Config, backend, device-list, and test-plan keys and their accepted values
- Statuses, results, and the exact text, order, and layout of console output
- File names and locations (for example result files), and what each contains
- Behavior that changed silently: retries, timeouts, ordering, what is shown or omitted
- Renamed or removed symbols, modules, and architecture or layer rules

### 3. Find where the docs talk about them
Search every documentation source, using both the old and the new wording:
- `docs/**/*.rst` and `docs/*.md`. Pages usually map as: `docs/reference/` (exact behavior), `docs/user-guide/` (how to), `docs/quickstart.rst` and `docs/use-cases.md` (examples with sample output), `docs/troubleshooting.rst`, `docs/architecture.rst` and `docs/concepts.rst` (design)
- `README.md`
- Docstrings and comments of the changed code
- Never edit generated output under `docs/build/`

Use `grep` for literals (flag names, status strings, message text) and read the surrounding section: a paragraph can be wrong without containing a changed literal.

### 4. Compare and classify
For each fact, record one finding:
- **Stale**: the docs describe the old behavior
- **Missing**: new behavior with no description where a reader would look for it
- **Contradictory**: two pages disagree with each other or with the code
- **Example drift**: a code block, sample command, or sample output no longer matches what the tool prints. Run the command when it is safe, and copy real output instead of retyping it.

Do not report style preferences or unrelated pre-existing problems.

### 5. Fix
- Edit the existing page and section that already covers the topic; add a new page only when none fits.
- Keep the voice and structure of the page (reStructuredText vs Markdown, list-table vs bullets, heading levels).
- Change only what the code change requires. Do not rewrite unrelated prose.
- When the fix needs a product decision (the behavior is ambiguous or the code looks wrong), report it to the user instead of documenting a guess.

### 6. Verify
```bash
uv run --group docs -- make -C docs html
uv run codespell --skip="docs/build" docs README.md
```
`--group docs` adds the Sphinx dependencies to the default environment; do not use `uv sync --only-group docs` locally, it removes the dev tools from the environment. The `--skip` keeps codespell away from the generated `docs/build/`, which exists locally but not in CI. CI runs the same build in `.github/workflows/docs.yml` and codespell in `.github/workflows/codespell.yml`.

- The build must finish with no new warning. Warnings in files you did not touch are pre-existing; mention them without fixing them.
- Check that every `:doc:`, `:ref:`, and relative link you added resolves (a broken one is reported as a warning).
- External links are checked by the separate `links-check.yml` workflow; do not add links without need.

### 7. Report
Summarize: the facts that changed, each finding (stale, missing, contradictory, example drift) with a link to the file, what was edited, anything left for the user to decide, and the docs build and codespell results.

## Completion Checks

- [ ] Every user-visible fact of the change was searched for in `docs/`, `README.md`, and docstrings
- [ ] No page still describes the old behavior, and no page contradicts another
- [ ] Sample commands and sample output match what the tool actually prints
- [ ] Only existing sections were edited unless no suitable page existed; `docs/build/` untouched
- [ ] `uv run --group docs -- make -C docs html` finishes with no new warning
- [ ] `uv run codespell --skip="docs/build" docs README.md` exits 0
- [ ] Open questions are reported, not guessed
