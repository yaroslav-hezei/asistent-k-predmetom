# Asistent k predmetom — AI assistant for course information

**Live demo: https://asistent-k-predmetom.vercel.app** · demo mode, the test accounts are listed on the login screen

A web app that answers students' questions about how a course really runs (grading, deadlines, attendance)
**before it starts**. The assistant answers from the official course information sheet in MAIS and from
answers of other students and teachers. Every answer shows the exact quote, its source, date and author.
When the sheet says nothing, the assistant says so ("Neviem"). The student can then publish the question to the
community, and the first answer becomes part of the assistant's knowledge at once. Teachers verify answers and add
their own up-to-date information.

Semester project for *Hospodárska informatika v praxi* (HIP 2026/27), TUKE FEI.

**Status:** MVP deployed; final user test done in December 2026 — 5 students, average SUS score **88** of 100 ([results](#final-user-test)).

![An answer from the course information sheet, with quotes and sources](docs/screenshots/answer.png)

## Why

In our survey of 16 students, most learned how a course runs at the first lecture (12 of 16) or from classmates
(9 of 16); only 2 of 16 named MAIS, and outdated information bothered 8 of 16.
The sheets do hold the facts (grading, conditions, literature), but they are long, rarely updated, and silent on
practical questions. The app makes the sheet searchable in plain language and fills its gaps with answers from
people who took the course.

## How it works

```mermaid
flowchart TD
    Q["Question<br/>about a course"] --> A{{"Sheet, teacher note<br/>or community<br/>answer it?"}}
    A -- yes --> R["Answer with quotes,<br/>source, date, author"]
    A -- no --> N["Neviem<br/>(I don't know)"]
    N --> P["Published to<br/>Otázky komunity"]
    P --> C["A student or<br/>teacher answers"]
    C --> K["Knowledge base<br/>at once (Neoverené)"]
    K --> V["Teacher verifies<br/>(Overené)"]
    K -. next question .-> A
```

- **One chat = one course.** The student picks a course (search, or "Moje predmety" from their study plan) and asks.
- **Answers with sources.** The answering model reads the whole information sheet of the course and cites numbered
  sources. Quotes, sections, dates and authors are filled in by code from the stored data, never written by the model.
  An answer with a number that no cited source contains is dropped and becomes "Neviem".
- **Outdated sheets.** Sheet sources carry a warning that the sheet may be outdated, unless a teacher added an
  up-to-date note for the course.
- **Community.** "Neviem" → "Zverejniť otázku" (similar existing questions are shown first). Anyone logged in can
  answer, except the asker; the asker gets a notification. Answers can be thanked ("Poďakovať").
- **Teachers.** "Overovanie": verify answers, add their own verified answer, hide spam, and write
  "Aktuálna informácia k predmetu" — a note the assistant always uses first, ahead of the sheet.
- **Languages.** Slovak and English interface. Questions in Slovak or Czech are answered in Slovak, all others in English.

![The assistant does not know: the question can be published to the community](docs/screenshots/neviem.png)

![Otázky komunity: open questions of the student's courses](docs/screenshots/community.png)

![The same question before and after a teacher verified the student's answer: Neoverené, then Overené](docs/screenshots/verified.png)

## Architecture

```mermaid
flowchart LR
    B["Browser"] --> F["Next.js frontend<br/>(Vercel)"]
    B -- "login only" --> SA["Supabase Auth"]
    F -- "REST + JWT" --> API["FastAPI backend<br/>(Vercel Functions)"]
    API --> DB[("Supabase Postgres<br/>+ pgvector")]
    API --> G["Gemini API<br/>answers + embeddings"]
    API --> M["MAIS snapshot<br/>(JSON, in memory)"]
```

| Part | Technology |
|---|---|
| Frontend | Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui, next-intl (SK / EN) |
| API contract | Pydantic models → `backend/openapi.json` → generated TypeScript types (`openapi-typescript`, `openapi-fetch`) |
| Backend | Python 3.12, FastAPI, psycopg |
| Data and login | Supabase: Postgres + pgvector, Supabase Auth |
| AI | Gemini Flash-Lite (answers, JSON output), `gemini-embedding-001` (768 dimensions; community answers and similar questions) |
| Hosting | Vercel (frontend and backend, region Dublin) + Supabase (eu-west-1), all on free tiers |
| CI | GitHub Actions: ruff, pytest with a local Supabase database, OpenAPI check, frontend lint / typecheck / build, evaluation checks |

Design rules:

- **The frontend is UI only.** All data goes through FastAPI, which verifies the Supabase login token.
- **Contract = code.** The Pydantic models are the source of truth; the TypeScript types are generated, never edited.
- **No pre-written answers and no model training.** All knowledge lives in the database: the MAIS sheets and
  the answers of people.
- **Retrieval within one course.** The sheet of the course goes to the model whole (no vector search needed for
  563 courses); community answers of the course are found by vector similarity; the teacher's note always goes first.

## Data

- **MAIS snapshot** (`data/mais/2026-27/`): all FEI Bachelor's and Master's programmes, full-time, 2026/27 —
  32 programmes, 563 courses with their information sheets. Collected by the scraper in `scripts/scraper/` from the
  public MAIS portal.
- **Test data**: 13 demo accounts (10 students of Hospodárska informatika Bc., 3 teachers) and 18 community
  questions, all marked `testovacie = true`. The questions were seeded without answers: an invented answer would
  become a source the assistant quotes.

## Quality

An evaluation set of 40 questions on 10 courses of Hospodárska informatika Bc. (`data/eval/`): for each course
3 questions answerable from the sheet (with the expected section and quote) and 1 the sheet cannot answer;
5 of the questions are in English. Scorer: `scripts/eval/score.py`; runners: `scripts/eval/run.py` (through the API, also
against production) and `backend/scripts/eval_answers.py` (the answering code directly).

| Check | Result |
|---|---|
| Right decision (answer vs. "Neviem") | 40 of 40 (answered 30 of 30, invented 0 of 10) |
| Answers citing the expected section and quote | 30 of 30 |
| Answer in the language of the question | 30 of 30 |

The prompt was tuned on these same 40 questions, so the numbers are optimistic. In production an answer usually takes
1–2 s, longer when the Gemini API is busy.

## Final user test

On 12 December 2026 five 3rd-year Bachelor's students of FEI TUKE (Hospodárska informatika and Inteligentné systémy)
tried the deployed app, one of them on a phone. Two scenarios tested the user experience, two the main functions;
after the scenario each tester filled in the System Usability Scale (SUS).

| Scenario | What it checks | Result |
|---|---|---|
| UX 1 | Find out what the zápočet of a next-semester course requires, and where the information comes from | correct answer from the sheet, without help |
| UX 2 | The assistant does not know: publish the question to the community | published in about a minute, without help |
| Functional 1 | A student's answer reaches the asker and the assistant | notification sent; the assistant cites the answer as "Neoverené" |
| Functional 2 | A teacher verifies the answer and adds a note about the course | the answer becomes "Overené"; the assistant answers from the note |

**Average SUS score: 88** (from 77.5 to 97.5); our target was 80.

What the test showed and what we changed:

| Finding | Change |
|---|---|
| 3 of 5 testers were unsure where to choose a course, or that every course has its own chat | the hint "Jeden chat = jeden predmet" is right under the heading; the chat field names the course |
| After an answer the chat field had to be clicked again | the field gets the focus back |
| It was not clear who answers a published question | the text under "Neviem" names other students and teachers |
| A question about a next-semester course was missing in its author's list (found while preparing the test) | "Otázky komunity" always lists the user's own questions |

## Repository

```
frontend/              Next.js app
backend/               FastAPI app: API, answering, knowledge base, scripts
supabase/migrations/   database schema
data/mais/2026-27/     MAIS snapshot (programmes, courses, information sheets)
data/eval/             evaluation questions
scripts/scraper/       MAIS scraper
scripts/eval/          evaluation validator and scorer
docs/design/           UI reference: hi-fi prototype, screens, changes after the prototype test
```

## Run locally

- Backend: [`backend/README.md`](backend/README.md) — run, checks, environment variables, database.
- Frontend: [`frontend/README.md`](frontend/README.md).
- Team setup, tasks and tools: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Team

Yaroslav Hezei, Bohdan Muzhyla, Mykola Parlach.
