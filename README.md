# Asistent k predmetom — AI assistant for course information

**Live demo: https://asistent-k-predmetom.vercel.app** · demo mode, the test accounts are listed on the login screen

A web app that answers students' questions about how a course really runs (grading, deadlines, attendance)
**before it starts**. The assistant answers from the official course information sheet in MAIS and from
answers of other students and teachers. Every answer shows the exact quote, its source, date and author.
When the sheet says nothing, the assistant says so ("Neviem"). The student can then publish the question to the
community, and the first answer becomes part of the assistant's knowledge at once. Teachers verify answers and add
their own up-to-date information.

Semester project for *Hospodárska informatika v praxi* (HIP 2026/27), TUKE FEI.

**Status:** MVP deployed; final user test in December 2026.

![An answer from the course information sheet, with quotes and sources](docs/screenshots/answer.png)

## Why

In our survey of 16 students, most learned how a course runs at the first lecture (12 of 16) or from classmates
(9 of 16); only 2 of 16 named MAIS, and outdated information bothered 8 of 16.
The sheets do hold the facts (grading, conditions, literature), but they are long, rarely updated, and silent on
practical questions. The app makes the sheet searchable in plain language and fills its gaps with answers from
people who took the course.

## How it works

```mermaid
flowchart LR
    Q["Student asks about a course"] --> A{"Answer in the sheet<br/>or in the community?"}
    A -- yes --> R["Answer with quotes,<br/>source, date and author"]
    A -- no --> N["Neviem (I don't know)"]
    N --> P["Question published to<br/>Otázky komunity"]
    P --> C["A student or teacher answers"]
    C --> K["The answer enters the knowledge base<br/>at once, marked Neoverené (unverified)"]
    K --> V["A teacher of the course verifies it<br/>(Overené) or hides spam"]
    K --> R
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
- **Languages.** Slovak and English interface; the assistant answers in the language of the question.

![The assistant does not know: the question can be published to the community](docs/screenshots/neviem.png)

![Otázky komunity: open questions of the student's courses](docs/screenshots/community.png)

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
- **Test data**: 13 demo accounts (10 students of Hospodárska informatika Bc., 3 teachers) and 18 open community
  questions, all marked `testovacie = true`. Seeded questions have no answers: an invented answer would become a
  source the assistant quotes.

## Quality

An evaluation set of 40 questions on 10 courses of Hospodárska informatika Bc. (`data/eval/`): for each course
3 questions answerable from the sheet (with the expected section and quote) and 1 the sheet cannot answer;
5 of the questions are in English. Scorer: `scripts/eval/`, runner: `backend/scripts/eval_answers.py`.

| Check | Result |
|---|---|
| Right decision (answer vs. "Neviem") | 40 of 40 (answered 30 of 30, invented 0 of 10) |
| Answers citing the expected section and quote | 30 of 30 |
| Answer in the language of the question | 30 of 30 |

The prompt was tuned on these same 40 questions, so the numbers are optimistic; the final user test checks the app
on real questions. In production an answer takes about 1.3 s.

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
