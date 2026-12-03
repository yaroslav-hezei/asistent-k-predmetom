"""Exercise the evaluation runner without using a real account or network."""

import importlib.util
import io
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location("eval_run", ROOT / "scripts/eval/run.py")
runner = importlib.util.module_from_spec(SPEC)
sys.path.insert(0, str(ROOT / "scripts/eval"))
try:
    SPEC.loader.exec_module(runner)
finally:
    sys.path.pop(0)

QUESTIONS = ROOT / "data/eval/questions.jsonl"
KEY = "synthetic-publishable-key"
PASSWORD = "synthetic-student-password"
TOKEN = "synthetic-token"


def http_error(code):
    return HTTPError(
        "http://fake",
        code,
        "failure",
        {},
        io.BytesIO(f"{KEY} {PASSWORD} {TOKEN}".encode()),
    )


def answer(found=True, sources=None):
    return {
        "answer": {
            "found": found,
            "text": "Ukážková odpoveď" if found else None,
            "sources": sources or [],
        }
    }


class API:
    def __init__(self, replies, login_error=None):
        self.replies = iter(replies)
        self.login_error = login_error
        self.logins = []
        self.asks = []

    def post(self, url, payload, headers):
        if url.endswith("/auth/v1/token?grant_type=password"):
            self.logins.append((url, payload, headers))
            if self.login_error:
                raise self.login_error
            return {"access_token": f"{TOKEN}-{len(self.logins)}"}
        assert url == "http://127.0.0.1:8000/ask"
        self.asks.append((payload, headers))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.fixture
def execute(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"SUPABASE_URL='https://auth.example/'\nSUPABASE_PUBLISHABLE_KEY=\"{KEY}\"\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(runner, "DEFAULT_ENV", env_file)
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.setattr(runner, "account_password", lambda _email: PASSWORD)
    output = tmp_path / "results.jsonl"
    waits = []

    def run(api, *options):
        return runner.main(
            ["--out", str(output), *options], post=api.post, sleep=waits.append
        )

    return run, output, waits


def test_mapping_order_selection_and_scoring(execute, capsys):
    run, output, waits = execute
    sources = [
        {
            "section": "Priebežné hodnotenie (PH)",
            "quote": "min. 11% z 20%.",
            "type": "sheet",
        },
        {"section": None, "quote": "Community answer", "type": "answer"},
    ]
    api = API([answer(sources=sources), answer(False)])
    assert run(api, "--only", "q005,q004,q001", "--limit", "2", "--show-answers") == 0
    questions, errors = runner.score.read_questions(QUESTIONS)
    assert not errors
    expected_payloads = [
        {"course_id": q["course_id"], "question": q["question"], "chat_id": None}
        for q in questions
        if q["id"] in {"q001", "q004"}
    ]
    assert [payload for payload, _ in api.asks] == expected_payloads
    assert [headers for _, headers in api.asks] == [
        {"Authorization": f"Bearer {TOKEN}-1"}
    ] * 2
    assert api.logins == [
        (
            "https://auth.example/auth/v1/token?grant_type=password",
            {"email": "student10@example.com", "password": PASSWORD},
            {"apikey": KEY},
        )
    ]
    results, errors, warnings = runner.score.read_results(output, {"q001", "q004"})
    assert not errors and not warnings
    assert results == {
        "q001": {
            "found": True,
            "answer": "Ukážková odpoveď",
            "sources": [
                {key: source[key] for key in ("section", "quote")} for source in sources
            ],
        },
        "q004": {"found": False, "answer": None, "sources": []},
    }
    assert waits == [5]
    printed = capsys.readouterr().out
    assert '2 questions sent, 1 answered, 1 "Neviem", 0 failed' in printed
    assert "38" in printed and "Ukážková odpoveď" in printed
    for secret in (TOKEN, KEY, PASSWORD):
        assert secret not in printed
        assert secret not in output.read_text(encoding="utf-8")


def test_retry_then_success(execute):
    run, output, waits = execute
    api = API([http_error(503), answer()])
    assert run(api, "--limit", "1", "--no-score") == 0
    assert len(api.asks) == 2
    assert waits == [10]
    assert len(output.read_text(encoding="utf-8").splitlines()) == 1


def test_network_exhausted_and_422_never_retried(execute, capsys):
    run, output, waits = execute
    api = API([URLError(TOKEN) for _ in range(4)] + [http_error(422), answer()])
    assert run(api, "--limit", "3", "--delay", "0.5", "--no-score") == 0
    assert waits == [10, 20, 40, 0.5, 0.5]
    assert len(api.asks) == 6
    assert json.loads(output.read_text(encoding="utf-8"))["id"] == "q003"
    printed = capsys.readouterr().out
    assert "q001: Network error or timeout after retries" in printed
    assert "q002: HTTP 422" in printed
    assert "2 failed" in printed
    for secret in (TOKEN, KEY, PASSWORD):
        assert secret not in printed


def test_401_refreshes_once_and_uses_new_token_for_next_question(execute, capsys):
    run, output, waits = execute
    api = API([http_error(401), http_error(401), answer()])
    assert run(api, "--limit", "2", "--no-score") == 0
    assert len(api.logins) == 2
    assert [headers["Authorization"] for _, headers in api.asks] == [
        f"Bearer {TOKEN}-1",
        f"Bearer {TOKEN}-2",
        f"Bearer {TOKEN}-2",
    ]
    assert "q001: HTTP 401" in capsys.readouterr().out
    assert waits == [3, 5]
    assert json.loads(output.read_text(encoding="utf-8"))["id"] == "q002"


def test_wrong_password(execute, capsys):
    run, output, waits = execute
    api = API([], login_error=http_error(400))
    assert run(api) == 1
    assert not output.exists()
    assert not api.asks and not waits
    printed = capsys.readouterr().out
    assert "Login rejected (HTTP 400)" in printed
    assert not any(secret in printed for secret in (KEY, TOKEN, PASSWORD))


def test_credentials_echoed_in_response_are_discarded(execute, capsys):
    run, output, _ = execute
    response = answer(sources=[{"section": None, "quote": f"Bearer {TOKEN}-1"}])
    assert run(API([response]), "--limit", "1") == 0
    printed = capsys.readouterr().out
    assert "q001: Response contained credentials." in printed
    assert TOKEN not in printed
    assert output.read_bytes() == b""


def test_env_file_and_environment_override(execute, tmp_path, monkeypatch):
    run, _, _ = execute
    env_path = tmp_path / "custom.env"
    env_path.write_text(
        "\n # comment\n SUPABASE_URL = 'https://other.example/'\n"
        'SUPABASE_PUBLISHABLE_KEY="a=b=c"\nIGNORED\n',
        encoding="utf-8-sig",
    )
    assert runner.read_env(env_path) == {
        "SUPABASE_URL": "https://other.example/",
        "SUPABASE_PUBLISHABLE_KEY": "a=b=c",
    }
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", KEY)
    api = API([answer()])
    assert run(api, "--env-file", str(env_path), "--limit", "1", "--no-score") == 0
    assert api.logins[0][0].startswith("https://other.example/")
    assert api.logins[0][2]["apikey"] == KEY


def test_unknown_question_is_an_input_error(execute, capsys):
    run, output, _ = execute
    api = API([])
    assert run(api, "--only", "q999") == 1
    assert "unknown question ID" in capsys.readouterr().out
    assert not api.logins and not output.exists()


def test_each_line_is_saved_before_the_next_request(execute):
    run, output, _ = execute

    def replies():
        yield answer()
        assert json.loads(output.read_text(encoding="utf-8"))["id"] == "q001"
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run(API(replies()), "--limit", "2")
    assert len(output.read_text(encoding="utf-8").splitlines()) == 1
