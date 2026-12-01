# TECHNICAL.md

Team Falcon, Innodata AI Hackathon 2026 Track 1. Base: pallets/click 8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), Harbor 0.25.x.

## 1. Models and tools (declared)

* **Claude Code** (headless `claude -p --output-format json --permission-mode acceptEdits`, `--model sonnet`) is the
  generator. The model is **Claude Sonnet 5.5** (`claude-sonnet-5-5`). Claude Code also used **Claude Haiku 5.5**
  (`claude-haiku-5-5`) for internal sub-steps; both appear in each task's `meta.json` `models_used`.
* The pipeline code itself was written with Claude Code (Sonnet 5.5) in an interactive session.
* An `anthropic` API backend exists (search/replace edit blocks) but has **not been run** (no API key available).
* Other tools: Harbor 0.25.0, Docker, pytest 9.2.0, Python 3.13 (task image), click 8.5.1.

Generation cost (all first-attempt successes):

| task | attempts | cost (USD) | turns |
|---|---|---|---|
| group-command-aliases | 1 | 0.5029 | 22 |
| option-conflicts-with | 1 | 0.2849 | 16 |
| choice-allow-prefix | 1 | 0.2636 | 13 |
| duration-param-type | 1 | 0.3411 | 21 |
| option-help-groups | 1 | 0.2899 | 19 |
| **total** | 5 | **1.6824** | **91** |

Task 1 was generated in an earlier phase, before the retry loop and `plan.json` existed (same spec text); its
`attempts.json` was reconstructed from `meta.json` and says so. The failure-case drafts cost a further $0.2925 / 15 turns.

## 2. Pipeline and variation strategy

`analyze` (AST scan of `src/click` into `surface.json`) -> `plan` -> `generate` -> `package` -> `validate` -> `diversity` -> `harbor`; `all` chains them.

* **Variation by construction.** `factory/taxonomy.py` has five behaviour categories mapped to different extension
  points: `command_dispatch`, `param_interaction`, `type_behaviour_change`, `new_param_type`, `help_rendering`.
  `plan` refuses to emit a plan unless there is exactly one task per category and every anchor resolves against the
  AST surface. `plan.json` is the only input `generate` reads.
* **Diversity check** (`reports/diversity.json`): unique category per task, and pairwise Jaccard of the sets of
  `(file, enclosing function)` touched by each solution patch (removed lines mapped on the base AST, added lines on the
  solved AST) must be <= 0.5. Result: unique categories, max Jaccard **0.4** (`option-conflicts-with` vs
  `option-help-groups`, sharing `Option.__init__` and the `Command` class body); the other non-zero pairs are 0.111 and 0.125.
* **Prompting.** `factory/prompts/generate.md` embeds the hard rules (no behaviour change, no new `to_info_dict` keys,
  new kwargs default to old behaviour, export public names, CliRunner tests, no network or warnings, instruction fully
  determines behaviour and never mentions tests or the solution) plus the source of the anchor functions.
* **Self-repair loop** (`factory/pipeline.py`): attempt 1 generates; any failed check (nop != 0.0, oracle != 1.0,
  mutation < 80 %, lint findings, < 6 F2P after pruning, packaging defect, novelty) feeds a failure summary (surviving
  mutants, failing tests, log tails) back to the model, which edits its previous worktree in place; max 2 retries.
  Every attempt is recorded in `generations/<id>/attempts.json`.

## 3. Design decisions

* **Reward semantics are exact.** `grade.py`: any pass_to_pass test that failed, errored or is missing gives 0.0;
  otherwise reward = F2P passed / F2P total. The same `grade.py` runs natively (inside Docker) and in Harbor.
* **Verifier "separate" mode + `artifacts`.** `task.toml` sets `[verifier] environment_mode = "separate"` and
  top-level `artifacts = ["/app/src"]`. The agent's edits to `src/` are copied into a clean verifier container, so an
  agent cannot tamper with tests, the grader or the plugin, and `harbor lint` rules `shared-verifier` and
  `agent-image-test-leak` stay clean. Consequence: edits outside `src/` are not graded.
* **Non-root agent.** The Dockerfile creates user `agent` (uid 1000) and `[agent] user = "agent"` (lint rule `root-agent`).
* **Pinned image digest.** `factory pin-image` resolves `python:3.13-slim` to a `sha256` digest stored in
  `factory/assets/image.lock.json` and rendered into every Dockerfile (lint rule `unpinned-image`).
* **P2P computed inside Docker.** The 2434 baseline-passing test ids come from running the full suite in the task image
  (Python 3.13, pytest 9.2.0), so version-dependent skips cannot make nop fail. `less` is installed because
  `test_echo_via_pager` needs it (without it 24 extra tests failed).
* **`--continue-on-collection-errors`.** At nop a feature test may fail to import new API; collection errors must not hide P2P results.
* **Null reward on crash.** If pytest produced no outcomes file, `grade.py` writes no `reward.txt` and exits non-zero,
  so Harbor records a null reward (error) instead of a misleading 0.0.
* **Pytest outcomes plugin** writes `{nodeid: outcome}` JSON; the grader reads only that, not log text.
* **LF enforcement.** `.gitattributes` has `* text=auto eol=lf`; files are written with `newline="\n"`. CRLF in a patch or shell script breaks them inside containers.
* **Windows.** `pathlib` everywhere; model worktrees are created under the system temp dir so the model does not read this repo's `CLAUDE.md`; `PYTHONIOENCODING=utf-8` for Harbor.
* **Determinism.** `replay` re-uses cached drafts; package, validate, diversity and Harbor steps are re-run from scratch every time and are idempotent.

## 4. Assumptions

* The base commit is fixed; `analyze` fetches it by hash, so results do not drift with upstream.
* Network is available for `git fetch`, apt, pip and the novelty check. Docker is running.
* Judges install `harbor==0.25.*` and run the factory with that interpreter (or have `harbor` on PATH).
* "Novelty" means the feature's new public identifiers are absent from upstream `main` `src/click` (checked 2026-11-30 at commit `08b803cf...` and re-checked on each validate).

## 5. Reused components

* **Harbor 0.25.x**: task format, `harbor lint`, `harbor run` nop/oracle.
* **click 8.5.1**: the code under change, its 2434-test suite as the P2P set, `CliRunner` for feature tests.
* **pytest 9.2.0**: test runner (plus a small outcomes plugin of ours).
* Mutation testing is our own AST-based implementation (no mutmut or cosmic-ray dependency).

## 6. Validation results

All five tasks pass on their first generation attempt; numbers below come from `reports/<id>/validation.json`,
`reports/<id>/harbor.json` and `reports/summary.md`, and were reproduced by `python -m factory all --backend replay`
in a fresh clone.

| task | category | F2P | native nop / oracle | harbor nop / oracle | mutation kill | lint (`--select ALL`) | novelty |
|---|---|---|---|---|---|---|---|
| group-command-aliases | command_dispatch | 10 | 0.0 / 1.0 | 0.0 / 1.0 | 23/25 (92 %) | clean | ok |
| option-conflicts-with | param_interaction | 10 | 0.0 / 1.0 | 0.0 / 1.0 | 19/20 (95 %) | clean | ok |
| choice-allow-prefix | type_behaviour_change | 10 | 0.0 / 1.0 | 0.0 / 1.0 | 15/16 (94 %) | clean | ok |
| duration-param-type | new_param_type | 26 | 0.0 / 1.0 | 0.0 / 1.0 | 32/33 (97 %) | clean | ok |
| option-help-groups | help_rendering | 10 | 0.0 / 1.0 | 0.0 / 1.0 | 7/7 (100 %) | clean | ok |

Each nop/oracle run uses the real `tests/test.sh` against the full click suite (2434 P2P ids). `duration-param-type`
has 9 test functions, one parametrized, giving 26 F2P node ids (above the 6-10 target; counted by test function it is 9).

## 7. Mutation testing

`factory/mutation.py` parses the solution patch, finds the lines it **adds**, and generates AST mutants only on those
lines: comparison flips (`>` to `<=` and so on), `True`/`False` swaps, `and`/`or` swaps, dropping `not`, replacing a
statement with `pass`, and integer +1. Each mutant is unparsed and compile-checked (non-compiling ones are skipped),
capped at 40, then all are run in ONE container by `mutation_runner.py`, running only the F2P tests. Kill rate target is >= 80 %.

Surviving mutants (full lists in `validation.json`):

* `group-command-aliases`: `core.py:1991` `return` -> `pass`, and `core.py:2148` `and` -> `or` (task 1 survivors were judged equivalent mutants when reviewed in the earlier phase).
* `option-conflicts-with`: `core.py:1374` `or` -> `and`.
* `choice-allow-prefix`: `types.py:376` replacing the `allow_prefix: bool` class annotation with `pass` (annotation only, no runtime effect, an equivalent mutant).
* `duration-param-type`: `types.py:984` `return` -> `pass`.
* `option-help-groups`: none.

Only the annotation survivor and those from task 1 were reviewed individually; the others were not triaged. Mutant
counts are small for `option-help-groups` (7), because the patch adds few mutable lines.

## 8. Failure cases

`reports/failure_cases.md` has the details. Three deliberately faulty drafts (`python -m factory faulty`) went through the real pipeline:

| defect | caught by | result |
|---|---|---|
| tests that already pass at base | package auto-prune | 3 tests pruned; task validates on attempt 1 |
| solution missing the ambiguous-prefix error | feature tests fail with the solution (oracle cannot reach 1.0) | repair loop fixed it; attempt 2 was a transient `claude -p` exit 1, attempt 3 succeeded |
| weak tests (`exit_code == 0` only) | mutation 6/16 = 37.5 % < 80 % | repair loop added specific tests; 15/16 on attempt 2 |

## 9. Manual fixes

**None.** No generated output (`instruction.md`, `solution.patch`, tests, `task.toml`) was edited by hand, so there is
no `reports/manual_fixes.md`. Hand edits were made only to the pipeline code. One later cosmetic edit changed a comment
in `test.sh` (a stale comment about writing 0.0), applied to the asset and the five packaged copies.

## 10. Limitations

* The `anthropic` backend is untested. `replay` and `claude-code` are the exercised paths.
* The repair loop was exercised only on the faulty drafts, not on a real generation failure (all five real tasks passed first time).
* Mutant counts are small for `option-help-groups` (7); the kill rate there is less informative.
* Only `src/` is carried to the verifier (`artifacts`), so edits elsewhere (docs, changelog, tests) are not graded.
* An AI-agent evaluation (`reports/agent_eval.md`) was not run: no API key was available for Harbor's agents.
* The run needs network access and Docker; the base image is digest-pinned, but apt and pip packages inside it are resolved at build time.
* Haiku 5.5 appears as a Claude Code sub-model in `models_used`; we did not choose it.
* A Docker daemon blip once made a Harbor oracle run fail with no reward; a rerun passed. No retry logic was added.
