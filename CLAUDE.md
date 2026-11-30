# click-task-factory — Innodata AI Hackathon 2026, Track 1 (Coding Task Factory)

Team Falcon (lead: Shaik Asad Ahmed). Deadline: **6 Dec 2026, 11:55 PM IST**. Finalists present 20 Dec.

## Goal
Build ONE reusable, automated pipeline that reads `pallets/click` at a fixed base commit and
produces realistic **feature-development** task packages (no bug fixes) in **Harbor 0.25.x** format.
It must output **5 substantively different tasks** (different behaviour/rules/interactions, not rewording).
Judges re-run the pipeline in Docker, so automated reliability matters more than hand-fixed output.

Judging: (1) Implementation & repeatability, (2) Validity & validation evidence (nop = 0.0, oracle = 1.0,
mutation testing strongly recommended), (3) Task quality & novelty.

## Verified facts (already checked; don't re-research)
- Repo: https://github.com/pallets/click — base = release tag **8.5.1**
  - `base_commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"` (full 40-char hash; must go in task.toml)
  - Python >= 3.11. At 8.5.1, `pytest` gives **2434 passed, 24 skipped, 1 xfailed** (Python 3.13, pytest 9.2.0).
  - pyproject: `filterwarnings = ["error"]` (any warning fails a test), `addopts = "-m 'not stress'"`.
  - License: BSD-3-Clause.
- Harbor 0.25.0: `pip install "harbor==0.25.*"`. Task layout (from `harbor task init`):
  ```
  <task>/instruction.md        # ONLY file the evaluated AI sees
  <task>/task.toml             # schema_version="1.4"; [task] name="org/name"; [metadata] is free-form
  <task>/environment/Dockerfile
  <task>/solution/solve.sh     # oracle uploads solution/ to /solution and runs solve.sh
  <task>/tests/test.sh         # tests/ is uploaded to /tests; must write /logs/verifier/reward.txt (float)
  ```
  - Reward is read from `/logs/verifier/reward.txt` (single float) or `reward.json`. A missing reward file means an error / null reward.
  - `harbor lint <task_dir>` works offline. Rules include: unpinned-image, unpinned-python-dependency,
    verifier-runtime-install, verifier-network-download, root-agent, shared-verifier, agent-image-test-leak.
    Aim for zero findings (`--select ALL` if possible).
  - Validation commands (from the guide):
    `harbor run -p <task_dir> -a nop -k 1 -o <out> --no-delete -y`    → expect 0.0
    `harbor run -p <task_dir> -a oracle -k 1 -o <out> --no-delete -y` → expect 1.0
- Upstream `main` (checked 30 Nov) has NONE of: command aliases, conflicts_with/mutually-exclusive options,
  help groups, a Duration type, Choice prefix matching. Re-check with `git grep` in the pipeline's novelty step.

## Required task package contents (per guide)
- `instruction.md`: full requirement spec (behaviour, API, error messages, edge cases). Never mention tests or the solution.
- `solution/solution.patch` + `solution/solve.sh` (`cd /app && git apply /solution/solution.patch`).
- `tests/`: new feature test file(s), `fail_to_pass.json`, `pass_to_pass.json` (SWE-bench style node IDs),
  `test.sh`, a grader script, and a pytest outcome plugin.
- `environment/Dockerfile`: builds click at base_commit. Suggested:
  `FROM python:3.13-slim` (pin by `@sha256:` digest; add a `factory pin-image` command that resolves it
  with `docker buildx imagetools inspect`), install git, then
  `git init && git fetch --depth 1 https://github.com/pallets/click <sha> && git checkout FETCH_HEAD`,
  then `pip install -e . pytest==9.2.0`. WORKDIR /app. Never copy tests into the image.
- `task.toml` `[metadata]`: repo_url, base_tag, base_commit, license, category, generator/model, f2p/p2p counts.

## Grading logic (must match the guide exactly)
- Any pass_to_pass test that failed, errored, or is missing → reward **0.0**.
- Otherwise reward = (# fail_to_pass passed) / (# fail_to_pass). All passed → 1.0.
- Skipped P2P tests are not failures.
- test.sh: copy `/tests/test_feature_*.py` into `/app/tests/`, run the FULL suite with
  `python -m pytest -p outcomes_plugin --continue-on-collection-errors -p no:cacheprovider tests/`
  (PYTHONPATH=/tests so the plugin loads), the plugin writes `{nodeid: outcome}` JSON, then
  `grade.py` writes reward.txt. Use the SAME grade.py natively and in Docker.
- Use `--continue-on-collection-errors`! At nop, a feature test that does `from click import Duration`
  at module level would otherwise abort the whole run and hide P2P results. Prefer `click.Duration`
  accessed inside test functions.
- **Compute pass_to_pass INSIDE the Docker image** (same Python as the environment), not on the host,
  otherwise version-dependent skips break nop.

## Pipeline architecture (Python package `factory/`, CLI `python -m factory ...`)
1. `analyze`  — clone/checkout base commit, run baseline suite, AST-scan `src/click` → `surface.json`
   (public API, ParamType subclasses, Option/Command kwargs, format_* methods, extension points).
2. `plan`     — pick N behaviour categories from a taxonomy mapped to extension points (one task per
   category, so the tasks differ by construction) → `plan.json`.
3. `generate` — per planned task, build a prompt (template + anchor source code + hard rules) and call a
   backend: `claude-code` (headless `claude -p` in a fresh worktree), `anthropic` (API), or `replay`
   (read cached drafts from `generations/<id>/`). Output: instruction.md, solution.patch, test file, meta.json.
   Self-repair loop: on validation failure, feed the failure log back (max 2 retries).
4. `package`  — write the Harbor directory into `tasks/<id>/`.
5. `validate` — per task, in a clean worktree: nop run (expect 0.0, all F2P fail, all P2P pass),
   oracle run (expect 1.0). **Auto-prune** feature tests that pass at nop (they don't test the feature).
   **Mutation testing**: mutate only the lines the solution patch adds (flip comparisons, True/False,
   and/or, drop `not`, replace statement with `pass`, int+1; skip mutants that don't compile; cap ~40),
   run F2P → report kill rate (target ≥ 80%). **Novelty**: the feature's identifiers are absent from upstream
   main. **Diversity**: unique category per task, pairwise Jaccard of touched (file, function) sets ≤ 0.5.
   Also run `harbor lint`.
6. `harbor`   — wrapper running the official nop/oracle `harbor run` commands and collecting rewards.
7. `report`   — `reports/validation.json` + `reports/VALIDATION.md` (table + logs + failure cases + manual fixes).
`python -m factory all` runs everything end-to-end. Every step must be idempotent and deterministic.

## Hard rules for generated tasks (put these in the generator prompt too)
- Must NOT change existing behaviour/output → never add keys to any `to_info_dict()` (test_info_dict.py breaks).
- New keyword args default to old behaviour. Add new public names to `click/__init__.py` if public.
- Tests use `click.testing.CliRunner`. No network, no real credentials, no warnings (filterwarnings=error).
- Every F2P test must FAIL at base and PASS with the solution. Aim for 6–10 tests per task.
- Instruction states exact API names, defaults, error message formats, and edge cases, so a
  correct implementation is fully determined by the instruction alone.

## The 5 planned tasks (one per category)
1. **command_dispatch — Group command aliases.** `Command(..., aliases=None)` stored as a tuple; `@group.command("list", aliases=["ls"])`.
   `Group.get_command` resolves aliases. `resolve_command` returns the CANONICAL name (so `ctx.invoked_subcommand` is canonical).
   Help "Commands" section shows `list (ls, l)`; hidden commands stay hidden. `add_command` raises
   `ValueError` (message names both commands) if an alias collides with another command's name or alias
   (re-registering the same name still overwrites as before). Works in chain mode. `list_commands` unchanged.
2. **param_interaction — `Option(conflicts_with=...)`.** Takes a str or a sequence of parameter names (stored as a tuple).
   If the option AND a named parameter are both explicitly given (source COMMANDLINE or ENVIRONMENT; defaults
   and default_map don't count), raise UsageError (exit 2): `"{a} cannot be used together with {b}."` using
   `param.get_error_hint(ctx)`. Declaring it on one side is enough. Check in `Command.parse_args` after
   params are processed (skip when resilient_parsing). Unknown names → `ValueError` at parse time.
3. **type_behaviour_change — `Choice(..., allow_prefix=False)`.** When True and there's no exact match, a unique prefix of a
   normalized choice resolves to it. Exact match wins. Ambiguous → fail: `"{value!r} is ambiguous, could be: 'stage', 'start'."`
   (in choice order). Empty string never matches. Respects case_sensitive and enums. Default False = unchanged. Don't touch
   to_info_dict or shell_complete.
4. **new_param_type — `click.Duration(min=None, max=None)` → `datetime.timedelta`.** Units w, d, h, m, s, ms (case-insensitive),
   compound in any order, each unit at most once, optional spaces ("1h 30m"), decimals ("1.5h"). A bare
   number alone = seconds. A timedelta passes through. Invalid/negative/empty → `"{value!r} is not a valid duration."`
   Bounds are inclusive: `"{value!r} is shorter than the minimum duration {min}."` / `"... longer than the maximum duration {max}."`
   (str(timedelta)). Export `click.Duration`; type name "duration".
5. **help_rendering — `Option(help_group=None)`.** Ungrouped options stay under "Options". Each group gets its own
   section titled by the group name, in order of first appearance, after "Options" (and before a Group's
   "Commands" section). Hidden options are excluded; a group with only hidden options isn't shown.

## Deliverables checklist (submission form)
- Public GitHub repo: pipeline + `tasks/` (5 packages) + `reports/` + README (setup and one-command run) + TECHNICAL.md
  (design decisions, assumptions, reused components, models/tools used — must declare Claude Code + model —
  variation strategy, validation results, failure cases, manual fixes).
- Demo video (pipeline end-to-end + harbor nop/oracle runs). Deck PDF ≤ 5 MB. Form: Prototype Brief
  (≤ 1024 chars), Tech Stack (≤ 1024 chars).
