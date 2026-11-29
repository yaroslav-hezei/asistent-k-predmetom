"""Seed "Otázky komunity" with open questions of the test students (test data, no answers).

    python scripts/seed_community.py --dry-run   # check the list, show what would be added
    python scripts/seed_community.py             # add the questions that are not there yet
    python scripts/seed_community.py --delete    # remove every seeded question

Run from `backend/` after `scripts/create_test_users.py`. Needs DATABASE_URL, and GEMINI_API_KEY
for the question vectors ("Podobné otázky"; without the key the questions are added without them).
The questions are in `scripts/seed_questions.json`. Only questions: a question states no fact about
a course, so the seed cannot put anything false into the assistant's sources; the answers are
written by people (testers) in the app. Every seeded question is marked `testovacie = true` and is
dated `hours_ago` back. Safe to run again: a seeded question with the same course and text is
skipped. `--delete` removes the seeded questions and everything written under them (answers,
thanks, notifications, the answers' knowledge chunks — by cascade).
"""

import argparse
import json
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

import psycopg  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from app import community, llm  # noqa: E402
from app.catalog import Catalog  # noqa: E402
from app.config import DEFAULT_MAIS_DATA_DIR, REPO_ROOT  # noqa: E402
from app.models.chat import QUESTION_MAX, QUESTION_MIN  # noqa: E402
from scripts.create_test_users import load_accounts  # noqa: E402

SEED_FILE = Path(__file__).with_name("seed_questions.json")

Embed = Callable[[Sequence[str]], list[list[float]]]


@dataclass(frozen=True)
class SeedQuestion:
    course_id: str
    course: str  # the course name, for people reading the file; checked against the catalogue
    author: str  # nickname of a test student
    hours_ago: int
    text: str


@dataclass(frozen=True)
class SeedResult:
    added: int
    skipped: int
    vectors: int


def load_seed(path: Path = SEED_FILE) -> list[SeedQuestion]:
    return [SeedQuestion(**item) for item in json.loads(path.read_text("utf-8"))["questions"]]


def check_seed(
    questions: Sequence[SeedQuestion], catalog: Catalog, students: set[str]
) -> list[str]:
    """Problems of the list (empty = fine): unknown course or name, author not a test student,
    text length, the same question twice, a date in the future."""
    problems = []
    seen = set()
    for number, question in enumerate(questions, 1):
        course = catalog.get_course(question.course_id)
        if course is None:
            problems.append(f"{number}: unknown course {question.course_id}")
        elif course.name != question.course:
            problems.append(f"{number}: course {question.course_id} is {course.name!r}")
        if question.author not in students:
            problems.append(f"{number}: {question.author} is not a test student")
        if not QUESTION_MIN <= len(question.text.strip()) <= QUESTION_MAX:
            problems.append(f"{number}: text must have {QUESTION_MIN}–{QUESTION_MAX} characters")
        if question.hours_ago < 0:
            problems.append(f"{number}: hours_ago must not be negative")
        key = (question.course_id, question.text.strip())
        if key in seen:
            problems.append(f"{number}: the same question twice")
        seen.add(key)
    return problems


def seeded_keys(conn: psycopg.Connection) -> set[tuple[str, str]]:
    rows = conn.execute("select course_id, text from public.questions where testovacie").fetchall()
    return {(course_id, text) for course_id, text in rows}


def seed(
    conn: psycopg.Connection,
    questions: Sequence[SeedQuestion],
    *,
    now: datetime,
    embed: Embed | None = None,
) -> SeedResult:
    """Add the questions that are not seeded yet (each in its own transaction), then their
    vectors in one embedding call. `conn` in autocommit mode."""
    authors = dict(
        conn.execute(
            "select nickname, id::text from public.profiles where testovacie and role = 'student'"
            " and nickname = any(%s)",
            [sorted({q.author for q in questions})],
        ).fetchall()
    )
    missing = sorted({q.author for q in questions} - authors.keys())
    if missing:
        raise RuntimeError(f"no test profile for {', '.join(missing)}: run create_test_users.py")
    existing = seeded_keys(conn)
    added: list[tuple[object, str]] = []
    for question in questions:
        text = question.text.strip()
        if (question.course_id, text) in existing:
            continue
        with conn.transaction():
            question_id = community.create_question(
                conn,
                user_id=authors[question.author],
                course_id=question.course_id,
                text=text,
                source_message_id=None,
            )
            conn.execute(
                "update public.questions set testovacie = true, created_at = %s where id = %s",
                [now - timedelta(hours=question.hours_ago), question_id],
            )
        added.append((question_id, text))
    vectors = 0
    if embed is not None and added:
        for (question_id, _), vector in zip(added, embed([text for _, text in added]), strict=True):
            community.set_question_vector(conn, question_id, vector, llm.EMBED_MODEL)
            vectors += 1
    return SeedResult(added=len(added), skipped=len(questions) - len(added), vectors=vectors)


def gemini_embedder(api_key: str) -> Embed:
    """Question vectors made the same way as for a question published in the app."""
    client = llm.make_client(api_key)
    return lambda texts: llm.embed_queries(client, llm.EMBED_MODEL, texts, llm.EMBED_QUERY_TASK)


def delete_seed(conn: psycopg.Connection) -> int:
    """Remove every seeded question (and, by cascade, what was written under it)."""
    return conn.execute("delete from public.questions where testovacie").rowcount


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--dry-run", action="store_true", help="check and show, write nothing")
    action.add_argument("--delete", action="store_true", help="remove every seeded question")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT / ".env")  # does not override variables already set
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("DATABASE_URL must be set (environment or .env in the repo root)")
        return 1

    questions = load_seed()
    students = {a["nickname"] for a in load_accounts()["accounts"] if a["role"] == "student"}
    problems = check_seed(questions, Catalog.load(DEFAULT_MAIS_DATA_DIR), students)
    if problems:
        print("seed_questions.json:", *problems, sep="\n  ")
        return 1

    with psycopg.connect(database_url, connect_timeout=10, autocommit=True) as conn:
        if args.delete:
            print(f"deleted {delete_seed(conn)} seeded questions")
            return 0
        existing = seeded_keys(conn)
        for question in questions:
            state = "exists" if (question.course_id, question.text.strip()) in existing else "new"
            print(f"[{state}] {question.course} · {question.author}: {question.text}")
        if args.dry_run:
            return 0
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            print("GEMINI_API_KEY not set: the questions are added without vectors")
        embed = gemini_embedder(api_key) if api_key else None
        result = seed(conn, questions, now=datetime.now(UTC), embed=embed)
        total = conn.execute(
            "select count(*), count(embedding) from public.questions where testovacie"
        ).fetchone()
    print(f"added {result.added}, already there {result.skipped}, vectors {result.vectors}")
    print(f"seeded questions in the database: {total[0]}, with a vector: {total[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
