## How to deliver (you are running headless in a git worktree of the base commit)

- Edit the solution directly in `src/click/`.
- Write `_draft/instruction.md` and `_draft/test_feature_{{SLUG}}.py` (create the `_draft/` directory;
  it is not part of the repo and is collected by the pipeline).
- You can smoke-check ideas with `PYTHONPATH=src python -c "..."`, but do not try to run the whole
  suite; the pipeline validates everything in Docker afterwards.
- Do not touch git state (no commits, no stash). When finished, reply with one short sentence.
