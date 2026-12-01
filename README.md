# click-task-factory

Innodata AI Hackathon 2026, Track 1 (Coding Task Factory), Team Falcon.

One reusable pipeline (`python -m factory ...`) that reads [pallets/click](https://github.com/pallets/click) at a
fixed base commit (tag 8.5.1, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces **5 substantively different
feature-development tasks** in **Harbor 0.25.x** format. Every task is validated in Docker (nop = 0.0, oracle = 1.0),
mutation-tested, linted with `harbor lint --select ALL`, and checked with the real `harbor run` nop and oracle commands.

## 30-second overview

```mermaid
flowchart LR
    A[analyze<br/>AST surface of click] --> P[plan<br/>taxonomy to plan.json]
    P --> G[generate<br/>claude-code / anthropic / replay<br/>+ self-repair loop]
    G --> K[package<br/>Harbor layout + auto-prune]
    K --> V[validate<br/>nop, oracle, mutation,<br/>novelty, lint]
    V -->|fails: feed logs back, max 2 retries| G
    V --> D[diversity<br/>categories + Jaccard]
    D --> H[harbor<br/>real nop + oracle runs]
    H --> S[reports/summary.md]
```

The tasks differ by construction: `plan` assigns exactly one task to each of five behaviour categories, and a
diversity check enforces unique categories and a pairwise Jaccard of touched `(file, function)` sets of at most 0.5.

## Prerequisites

* Docker (Docker Desktop on Windows/macOS), running. All click tests run inside Docker, never on the host.
* Python 3.11+
* `pip install "harbor==0.25.*"` (see `requirements.txt`), and run the factory with the interpreter that has it
  (or put `harbor` on `PATH`).
* Network access: the click checkout, the Docker image build (apt, pip, `git fetch` of the base commit) and the novelty check need it.
* No API key is needed for the judge run (`replay`). Regenerating tasks needs the `claude` CLI (Claude Code) logged in.

## One-command judge run

```
git clone https://github.com/shaikasadahmed2k23/click-task-factory
cd click-task-factory
python -m venv .venv
.venv/Scripts/pip install "harbor==0.25.*"        # Linux/macOS: .venv/bin/pip
.venv/Scripts/python -m factory all --backend replay   # Linux/macOS: .venv/bin/python
```

`all --backend replay` runs: analyze, baseline (full click suite in Docker, 2434 passed), plan, then for each task
package, validate (nop, oracle, mutation, novelty, lint), then diversity, then real `harbor run` nop and oracle for each
task. It re-uses the cached model output in `generations/`, so it costs nothing in API fees. Expect tens of minutes (not benchmarked precisely),
mostly Docker builds and the Harbor runs. Exit code 0 means everything passed.

### Expected output

```
| task | category | F2P | native nop/oracle | harbor nop/oracle | mutation kill | lint | novelty | attempts | cost $ | turns |
|---|---|---|---|---|---|---|---|---|---|---|
| group-command-aliases | command_dispatch | 10 | 0.0/1.0 | 0.0/1.0 | 23/25 (92%) | clean | ok | 1 | 0.5029 | 22 |
| option-conflicts-with | param_interaction | 10 | 0.0/1.0 | 0.0/1.0 | 19/20 (95%) | clean | ok | 1 | 0.2849 | 16 |
| choice-allow-prefix | type_behaviour_change | 10 | 0.0/1.0 | 0.0/1.0 | 15/16 (94%) | clean | ok | 1 | 0.2636 | 13 |
| duration-param-type | new_param_type | 26 | 0.0/1.0 | 0.0/1.0 | 32/33 (97%) | clean | ok | 1 | 0.3411 | 21 |
| option-help-groups | help_rendering | 10 | 0.0/1.0 | 0.0/1.0 | 7/7 (100%) | clean | ok | 1 | 0.2899 | 19 |

Diversity: unique categories = True, max pairwise Jaccard = 0.4 (threshold 0.5) -> OK
ALL OK: True
```

(also written to `reports/summary.md` and `reports/summary.json`). The cost and turn columns come from the cached
generation records.

## The five tasks

| task | category | feature |
|---|---|---|
| `group-command-aliases` | command_dispatch | `aliases=` on commands, resolved by `Group.get_command`; canonical names in `ctx.invoked_subcommand`; help shows `list (ls, l)`; alias collisions raise `ValueError` |
| `option-conflicts-with` | param_interaction | `Option(conflicts_with=...)`: giving both options explicitly is a usage error |
| `choice-allow-prefix` | type_behaviour_change | `Choice(..., allow_prefix=True)`: unique-prefix matching, ambiguity error |
| `duration-param-type` | new_param_type | `click.Duration(min, max)` converting `"1h 30m"` style strings to `timedelta` |
| `option-help-groups` | help_rendering | `Option(help_group=...)`: grouped option sections in `--help` |

Full behaviour specs are in `plan.json` (input to the generator) and each `tasks/<id>/instruction.md` (what the evaluated agent sees).

## Commands

```
python -m factory analyze | build-image | baseline | pin-image | plan | diversity | faulty
python -m factory generate <id> [--backend claude-code|anthropic|replay] [--max-retries 2] [--seed-draft]
python -m factory package|validate|harbor <id>
python -m factory all [--backend replay|claude-code|anthropic] [--tasks ID ...]
```

To regenerate from scratch with Claude Code (costs about $1.7 for all five): `python -m factory all --backend claude-code`.

## Repository layout

```
factory/            the pipeline (analyze, plan, taxonomy, generate, pipeline, package, validate, mutation,
                    diversity, harbor, allrun, faulty, cli) + assets/ (test.sh, grade.py, outcomes_plugin.py,
                    Dockerfile template, pinned image digest) + prompts/
plan.json           the 5-task plan (generated by `plan`, read by `generate`)
generations/<id>/   cached model output: instruction.md, solution.patch, test file, prompt, attempts.json
generations/_faulty deliberately faulty drafts (failure-case evidence)
tasks/<id>/         the 5 Harbor task packages (instruction.md, task.toml, environment/, solution/, tests/)
reports/<id>/       validation.json, harbor.json, prune.json, mutation results, logs
reports/            summary.md/json, diversity.json, failure_cases.md, agent_eval.md
TECHNICAL.md        design decisions, validation table, limitations
```

## Windows notes

* PowerShell + Docker Desktop is the tested setup. All paths use `pathlib`; `.gitattributes` forces LF for every file
  (patches and shell scripts must stay LF or they break inside Linux containers).
* The pipeline sets `PYTHONIOENCODING=utf-8` for the Harbor CLI subprocesses (its output contains non-cp1252 glyphs).
* Worktrees for the model run live under the system temp directory, outside this repo, so the headless model does
  not pick up this repo's `CLAUDE.md`.
* `.work/` (scratch, click checkout, Docker contexts) and `.venv/` are git-ignored.
* A single `docker daemon is not running` blip can happen during long runs on Docker Desktop; re-running the command fixes it.

## License

Pipeline code: MIT (`LICENSE`). click is BSD-3-Clause and the task patches and tests derive from it (`NOTICE`).
