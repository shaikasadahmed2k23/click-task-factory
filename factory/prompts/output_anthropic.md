## How to deliver (plain text reply, no tools available)

Reply with exactly these sections, in this order, nothing else.

For each edit to a file under `src/click/`, one block (the SEARCH text must match the file EXACTLY,
including indentation, and be unique in that file; keep SEARCH blocks small):

### EDIT src/click/<file>.py
<<<<<<< SEARCH
...exact existing lines...
=======
...replacement lines...
>>>>>>> REPLACE

Then the test file:

### FILE test_feature_{{SLUG}}.py
```python
...
```

Then the instruction:

### FILE instruction.md
```markdown
...
```
