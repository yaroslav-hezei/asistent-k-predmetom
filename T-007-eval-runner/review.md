# Review — T-007

<!-- Append-only. One round per report round. -->

## Round 1 · 2026-12-03
Verdict: accepted

Checked:
- PR #34 (`d2ab64b`, one commit on top of the current `main`): only `scripts/eval/run.py`,
  `scripts/eval/tests/test_run.py` and `data/eval/README.md` changed — nothing outside the task. CI `validate` green.
- `pytest scripts/eval/tests` → 145 passed; `python scripts/eval/validate.py` → Errors 0, warnings 0;
  `ruff check` + `ruff format --check` on both new files → clean; `run.py --limit 0` → exit 2.
- Live, against the local backend with the real assistant (the language model reached `main` after the brief was
  written, so this also checks that the runner works unchanged, as required): `run.py --limit 3` → 3 answered,
  0 failed, citations full 3 / 3, exit 0; `score.py --results <that file>` alone prints an identical report (diff
  empty). `--only q001,q004 --show-answers` → q001 answered with a full citation, q004 "Neviem".
- Stopped backend (an unused port, `--only q001`) → exit 0 after 79 s of retries,
  `q001: Network error or timeout after retries`, 0 result lines.
- Wrong password (password lookup replaced in a small script) → `ERROR: Login rejected (HTTP 400). Check the test
  account and password.`, exit 1, no results file.
- Secrets: grep of every output and results file of these runs for the publishable key, the demo password and
  JWT-shaped strings (`eyJ…`) → 0 hits.
- Done when: all items met. Your full 40-question run used the placeholder answers, as the brief asked — those
  scores say nothing about the assistant's quality and are not used anywhere.
- Good: the 401 diagnosis (a token issued ~2 s "in the future" by the clock of the machine running the backend)
  is a real backend issue, found because the runner logs in like a user; tests need no network, waits are
  injected, and each results line is written before the next request (tested).

Fix (done by us in a follow-up PR — nothing for you to do):
1. `backend/app/auth.py:39` — the backend checks the token's "issued at" time with zero tolerance, so on a machine
   whose clock is behind Supabase's the first request after login gets 401. We add a small tolerance (`leeway`).
   The 3-second wait in `run.py` then stays harmless; it is kept.
2. `scripts/eval/run.py:284`, `data/eval/README.md:165` — on Windows Python's `urllib` tries IPv6 first for
   `localhost` and adds about 2 s to every request (uvicorn listens on IPv4). The default becomes
   `http://127.0.0.1:8000`. The brief asked for `localhost` — our mistake.

Notes:
- Your runs left about 85 chats of `student10` in the shared database; test chats are deleted before the final
  test, no action needed.

Answers:
- none
