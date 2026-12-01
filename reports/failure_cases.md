# Failure-case evidence

Three deliberately faulty drafts were built by `python -m factory faulty` (code: `factory/faulty.py`) into
`generations/_faulty/`. All derive from the real `choice-allow-prefix` draft and are **not** part of the 5 real
tasks (`tasks/_faulty/` is git-ignored; the evidence lives in `generations/_faulty/*` and `reports/_faulty/*`).

Each was run through the real pipeline with the `claude-code` backend, using the draft as attempt 1
(`--seed-draft`), so any repair attempt is a real `claude -p` call:

```
python -m factory generate _faulty/<name> --backend claude-code --seed-draft
```

| draft | injected defect | what caught it | outcome |
|---|---|---|---|
| `a-already-passing` | 3 extra tests that exercise only pre-existing behaviour | **package auto-prune** | pruned, task validates on attempt 1 |
| `b-missing-behaviour` | solution patch without the ambiguous-prefix error | **oracle run of the feature tests** (3 of 10 fail with the solution) | repair loop fixed it on attempt 3 |
| `c-weak-tests` | 8 parametrized tests asserting only `exit_code == 0` | **mutation kill rate 6/16 = 37.5 % < 80 %** | repair loop fixed it on attempt 2 (15 F2P, 15/16 = 93.8 %) |

## a) Test that already passes at base: auto-prune

`reports/_faulty/a-already-passing/prune.json`:

```
pruned: test_exact_match_without_prefix_option
        test_invalid_choice_message_is_unchanged
        test_case_insensitive_exact_match_without_prefix_option
```

Package runs the feature tests twice in Docker (with and without the solution). A test that passes without the
solution does not test the feature, so it is removed from the test file and from `fail_to_pass.json`. The 10
genuine tests remain: nop 0.0, oracle 1.0, mutation 15/16, lint clean. Attempts: 1, no model calls (cost $0).

## b) Solution missing a behaviour: oracle failure + repair loop

The patch fell through to the generic `'st' is not one of ...` message for ambiguous prefixes.

* **Attempt 1 (seeded):** package refuses the draft. With the solution applied, 3 feature tests fail
  (`test_ambiguous_message_exact`, `test_case_insensitive_prefix_and_ambiguity_uses_original_input`,
  `test_enum_prefix`), so the oracle could never reach 1.0. Reason recorded: `packaging failed (draft defect)`.
  Note: because every F2P test must pass with the solution, this defect is caught while packaging, before the
  full `validate` oracle run.
* **Attempt 2 (repair):** the `claude -p` call exited with status 1 and no stderr (a transient CLI failure). It is
  recorded in `attempts.json` as `generation: claude -p failed (1)`; the loop used the next retry.
* **Attempt 3 (repair):** the model re-added the ambiguity branch; 10/10 F2P, nop 0.0, oracle 1.0, mutation 15/16,
  lint clean. Repair cost $0.094, 7 turns.

The failed attempt's patch is kept in `generations/_faulty/b-missing-behaviour/attempts/attempt_1/`.

## c) Weak tests: mutation score rejects the task

Attempt 1 packaged cleanly (8 F2P, nop 0.0, oracle 1.0) but **killed only 6 of 16 mutants (37.5 %)**.
Surviving mutants (from the feedback sent to the model), e.g.:

```
types.py:481 boolop And->Or           types.py:491 cmp Gt->LtE   (ambiguity check)
types.py:492 stmt Assign -> pass      types.py:493/501 stmt Expr -> pass   (error message / fail call)
types.py:376..382 attribute and default (allow_prefix False->True)
```

The check `mutation_kill_rate_ge_80` failed, so the task was rejected and the survivors were fed back.
**Attempt 2 (repair):** the model added tests for ambiguous errors, the exact error text, the default value and
exact-match precedence. The result is 15 F2P, mutation 15/16 (93.8 %), all checks pass. Repair cost $0.199, 8 turns.
The failed attempt's tests are in `generations/_faulty/c-weak-tests/attempts/attempt_1/`.

## Totals

Repair-loop model usage over the two repaired drafts: $0.2925, 15 turns. Per-draft records:
`generations/_faulty/<name>/attempts.json`; console logs: `reports/_faulty/<name>/run.log`;
validation reports: `reports/_faulty/<name>/validation.json`.
