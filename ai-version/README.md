# ai-version/ — quarantine

Stage 7 of the assignment. **Nothing in this folder is part of the submitted API.**

The hand-built implementation lives in [`../app/`](../app/) and does not import
anything from here. This code exists to be reviewed, not to be run in production
or graded as my work.

| File | What it is |
|---|---|
| [`PROMPT.md`](PROMPT.md) | The prompt given to the AI — plus the rematch prompt |
| [`main.py`](main.py) | The AI's output, kept **unedited** so the comparison stays honest |
| [`COMPARISON.md`](COMPARISON.md) | What broke when both versions were run side by side |

## Run it alongside the real API

```bash
uvicorn app.main:app --port 8000     # hand-built
cd ai-version && uvicorn main:app --port 8001   # AI version
```

## Diff the two

```bash
git diff --no-index app/main.py ai-version/main.py
```

## Do not fix the bugs in `main.py`

They are the evidence. `COMPARISON.md` cites specific lines and reproduces
specific failures; patching them would make that document a work of fiction.
