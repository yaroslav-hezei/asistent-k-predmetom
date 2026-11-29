"""The seed of "Otázky komunity" without a database: the shipped list and its checks.

Writing to the database is tested in test_db.py.
"""

import pytest

from app.catalog import Catalog
from app.config import DEFAULT_MAIS_DATA_DIR
from scripts.create_test_users import load_accounts
from scripts.seed_community import SeedQuestion, check_seed, load_seed


@pytest.fixture(scope="module")
def catalog():
    return Catalog.load(DEFAULT_MAIS_DATA_DIR)


@pytest.fixture(scope="module")
def students():
    return {a["nickname"]: a for a in load_accounts()["accounts"] if a["role"] == "student"}


def test_the_shipped_list_is_valid(catalog, students):
    questions = load_seed()
    assert len(questions) == 18
    assert check_seed(questions, catalog, set(students)) == []


def test_every_question_is_in_its_authors_study_plan(catalog, students):
    """So the author's classmates (same year) see it in "Všetky moje predmety" and in the badge."""
    for question in load_seed():
        study = students[question.author]["study"]
        plan = catalog.program_courses(study["program_id"], study["year"], study["semester"])
        assert question.course_id in {item.course.id for item in plan}, question.text


def test_every_year_has_questions_of_classmates(students):
    """Each test student sees at least one question they did not ask (their badge is not 0)."""
    questions = load_seed()
    for nickname, account in students.items():
        year = account["study"]["year"]
        classmates = [
            q
            for q in questions
            if q.author != nickname and students[q.author]["study"]["year"] == year
        ]
        assert classmates, nickname


def test_check_seed_finds_problems(catalog):
    good = SeedQuestion("65954478", "Základy algoritmizácie a programovania", "student01", 5, "Ok?")
    bad = [
        good,
        good,  # twice
        SeedQuestion("999", "Nič", "student01", 1, "Otázka?"),
        SeedQuestion("65954478", "Iný názov", "student01", 1, "Otázka 2?"),
        SeedQuestion("65954478", good.course, "vyucujuci01", 1, "Otázka 3?"),
        SeedQuestion("65954478", good.course, "student01", -1, "Otázka 4?"),
        SeedQuestion("65954478", good.course, "student01", 1, "  a "),
    ]
    problems = check_seed(bad, catalog, {"student01"})
    assert problems == [
        "2: the same question twice",
        "3: unknown course 999",
        "4: course 65954478 is 'Základy algoritmizácie a programovania'",
        "5: vyucujuci01 is not a test student",
        "6: hours_ago must not be negative",
        "7: text must have 3–1000 characters",
    ]
