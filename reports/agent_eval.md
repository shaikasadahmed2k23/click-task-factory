# AI agent evaluation: not run (no usable credentials)

**Status: skipped.** Harbor 0.25.0 ships many built-in agents (`harbor agent list`: claude-code, codex,
gemini-cli, goose, aider, openhands, terminus-style agents, ...). The nop/oracle checks are the ones the task
validity depends on, and those pass for all 5 tasks. An agent evaluation was attempted but could not run.

| task | agent | model | reward | time | notes |
|---|---|---|---|---|---|
| group-command-aliases | claude-code | anthropic/claude-sonnet-5-5 | n/a | n/a | not run |
| option-conflicts-with | claude-code | anthropic/claude-sonnet-5-5 | n/a | n/a | not run |
| choice-allow-prefix | claude-code | anthropic/claude-sonnet-5-5 | n/a | n/a | probe aborted (see below) |
| duration-param-type | claude-code | anthropic/claude-sonnet-5-5 | n/a | n/a | not run |
| option-help-groups | claude-code | anthropic/claude-sonnet-5-5 | n/a | n/a | not run |

## Why

* `harbor agent auth claude-code` shows that Harbor's `claude-code` agent authenticates inside the task container
  with `ANTHROPIC_API_KEY` (or `ANTHROPIC_AUTH_TOKEN`) from the host environment.
* This machine has neither variable set. The only Claude credential present is the interactive Claude Code
  subscription login. That token is deliberately **not** copied into task containers, so no key-based agent run
  was possible.
* A probe `harbor run -p tasks/choice-allow-prefix -a claude-code -m anthropic/claude-sonnet-5-5 -k 1` started
  (Harbor builds the environment and installs Claude Code in the container) but would have failed at the first
  model call, so it was stopped and no reward was produced. No API cost was incurred.

## How to run it (needs a key; budget well under $5 for 5 tasks at -k 1)

```
set ANTHROPIC_API_KEY=...
for each task in tasks/:
  harbor run -p tasks/<task> -a claude-code -m anthropic/claude-sonnet-5-5 -k 1 -o .work/harbor_agent/<task> --no-delete -y
```

Reward semantics are unchanged: 1.0 only if every F2P test passes and no P2P test regresses.
