"""Ask the evaluation questions through the API and score the resulting answers."""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import score

ROOT = score.ROOT
DEFAULT_ENV = ROOT / ".env"
TEST_USERS = ROOT / "backend/scripts/test_users.json"
RETRY_DELAYS = (10, 20, 40)
RETRY_STATUSES = {429, 502, 503, 504}
TOKEN_RETRY_DELAY = 3


class RunError(Exception):
    """A safe diagnostic that never includes HTTP headers or body content."""


class LoginError(RunError):
    pass


class NoRedirect(HTTPRedirectHandler):
    # Never forward a bearer token or API key to a redirected endpoint.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_env(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        if separator:
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[key.strip()] = value
    return values


def base_url(value: str, label: str) -> str:
    try:
        parts = urlsplit(value)
        if (
            parts.scheme in {"http", "https"}
            and parts.hostname
            and not parts.username
            and "@" not in parts.netloc
            and not parts.query
            and not parts.fragment
        ):
            return value.rstrip("/")
    except ValueError:
        pass
    raise RunError(
        f"{label} must be an HTTP(S) base URL without credentials, query, or fragment."
    )


def account_password(email: str) -> str:
    try:
        users = json.loads(TEST_USERS.read_text(encoding="utf-8"))
        for account in users["accounts"]:
            if account["email"].casefold() == email.casefold():
                password = users["passwords"][account["role"]]
                if isinstance(password, str) and password:
                    return password
                break
        else:
            raise LoginError(
                "Unknown test account. Choose an email from test_users.json."
            )
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    raise LoginError("Cannot load test account credentials from test_users.json.")


def post_json(url: str, payload: dict, headers: dict) -> dict:
    request = Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with build_opener(NoRedirect()).open(request, timeout=60) as response:
        try:
            data = json.load(response)
        except ValueError:
            raise RunError("Invalid JSON response.") from None
    if not isinstance(data, dict):
        raise RunError("Expected a JSON object in the response.")
    return data


def login(post, auth_url, key, email, password) -> str:
    try:
        response = post(
            auth_url + "/auth/v1/token?grant_type=password",
            {"email": email, "password": password},
            {"apikey": key},
        )
    except HTTPError as error:
        code = error.code
        error.close()
        if code in {400, 401}:
            raise LoginError(
                f"Login rejected (HTTP {code}). Check the test account and password."
            ) from None
        raise LoginError(f"Login failed (HTTP {code}).") from None
    except (URLError, OSError, HTTPException):
        raise LoginError("Login failed: network error or timeout.") from None
    except (RunError, ValueError):
        raise LoginError(
            "Login failed: invalid Auth response or configuration."
        ) from None
    token = response.get("access_token")
    if not isinstance(token, str) or not token or any(char.isspace() for char in token):
        raise LoginError("Login response did not contain a valid access token.")
    return token


def to_result(identifier: str, response: dict) -> dict:
    try:
        answer = response["answer"]
        found, value, sources = answer["found"], answer["text"], answer["sources"]
        if type(found) is not bool or not isinstance(sources, list):
            raise ValueError
        if value is not None and not isinstance(value, str):
            raise ValueError
        if found and (value is None or not value.strip()):
            raise ValueError
        mapped = []
        for source in sources:
            section, quote = source["section"], source["quote"]
            if (section is not None and not isinstance(section, str)) or not isinstance(
                quote, str
            ):
                raise ValueError
            mapped.append({"section": section, "quote": quote})
    except (KeyError, TypeError, ValueError):
        raise RunError("Malformed answer in /ask response.") from None
    return {"id": identifier, "found": found, "answer": value, "sources": mapped}


def ask_question(post, sleep, api, question, token, renew):
    payload = {
        "course_id": question["course_id"],
        "question": question["question"],
        "chat_id": None,
    }
    retry_delays = iter(RETRY_DELAYS)
    refreshed = False
    while True:
        try:
            response = post(api + "/ask", payload, {"Authorization": f"Bearer {token}"})
            return to_result(question["id"], response)
        except HTTPError as error:
            code = error.code
            error.close()
            if code == 401 and not refreshed:
                token = renew()
                refreshed = True
                # The API rejects a JWT issued ahead of its local clock.
                sleep(TOKEN_RETRY_DELAY)
                continue
            failure = f"HTTP {code}"
            if code not in RETRY_STATUSES:
                raise RunError(failure) from None
        except (URLError, OSError, HTTPException):
            failure = "Network error or timeout"
        except ValueError:
            raise RunError("Invalid API request configuration.") from None
        delay = next(retry_delays, None)
        if delay is None:
            raise RunError(f"{failure} after retries")
        sleep(delay)


def positive_int(value: str) -> int:
    count = int(value)
    if count <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return count


def nonnegative_seconds(value: str) -> float:
    seconds = float(value)
    if not math.isfinite(seconds) or seconds < 0:
        raise argparse.ArgumentTypeError("must be a finite nonnegative number")
    return seconds


def run_questions(args, questions, post, sleep, monotonic, authenticate, key, password):
    tokens = set()

    def renew():
        nonlocal token
        token = authenticate()
        tokens.add(token)
        return token

    token = renew()
    failures, timings = [], []
    found = abstained = 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as results:
        for index, question in enumerate(questions):
            if index:
                sleep(args.delay)
            started = monotonic()
            try:
                result = ask_question(post, sleep, args.api, question, token, renew)
                texts = [result["answer"]]
                for source in result["sources"]:
                    texts.extend(source.values())
                if any(
                    secret in value
                    for value in texts
                    if value is not None
                    for secret in tokens | {key, password}
                ):
                    raise RunError("Response contained credentials.")
                line = json.dumps(result, ensure_ascii=False)
                line.encode("utf-8")
            except LoginError:
                raise
            except (RunError, UnicodeError) as error:
                message = (
                    "Invalid text encoding in response."
                    if isinstance(error, UnicodeError)
                    else str(error)
                )
                failures.append((question["id"], message))
                continue
            timings.append(monotonic() - started)
            results.write(line + "\n")
            results.flush()
            found += result["found"]
            abstained += not result["found"]

    print(f"Results: {args.out}")
    print(
        f"Run summary: {len(questions)} questions sent, {found} answered, "
        f'{abstained} "Neviem", {len(failures)} failed.'
    )
    if timings:
        print(
            f"Response time (successful questions): average {sum(timings) / len(timings):.2f} s, "
            f"maximum {max(timings):.2f} s."
        )
    else:
        print("Response time: unavailable (no successful questions).")
    for identifier, failure in failures:
        print(f"  {identifier}: {failure}")


def main(
    argv: list[str] | None = None,
    *,
    post=post_json,
    sleep=time.sleep,
    monotonic=time.monotonic,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--questions", type=Path, default=ROOT / "data/eval/questions.jsonl"
    )
    # 127.0.0.1, not localhost: on Windows urllib tries IPv6 first and adds ~2 s per request
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--email", default="student10@example.com")
    parser.add_argument(
        "--env-file", type=Path, help="Defaults to the repository .env if it exists"
    )
    parser.add_argument("--delay", type=nonnegative_seconds, default=5)
    parser.add_argument(
        "--out", type=Path, help="Defaults to scratch/eval/results-<timestamp>.jsonl"
    )
    parser.add_argument("--only", help="Comma-separated question IDs")
    parser.add_argument("--limit", type=positive_int)
    parser.add_argument("--no-score", action="store_true")
    parser.add_argument("--show-answers", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    questions, errors = score.read_questions(args.questions)
    if errors:
        for error in sorted(errors, key=lambda item: item.line):
            print(error.format("ERROR"))
        return 1
    if args.only is not None:
        identifiers = {part.strip() for part in args.only.split(",")}
        if not identifiers <= {question["id"] for question in questions}:
            print("ERROR: --only contains an empty or unknown question ID.")
            return 1
        questions = [
            question for question in questions if question["id"] in identifiers
        ]
    questions = questions[: args.limit]

    if args.out is None:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        args.out = ROOT / "scratch/eval" / f"results-{timestamp}.jsonl"
    try:
        if args.out.exists():
            raise RunError("Results already exist at --out. Choose a new path.")
        env_path = args.env_file or DEFAULT_ENV
        env = (
            read_env(env_path) if args.env_file is not None or env_path.exists() else {}
        )
        supabase_url = os.environ.get("SUPABASE_URL", env.get("SUPABASE_URL"))
        key = os.environ.get(
            "SUPABASE_PUBLISHABLE_KEY", env.get("SUPABASE_PUBLISHABLE_KEY")
        )
        if not supabase_url or not key:
            raise RunError(
                "Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in the environment or env file."
            )
        auth_url = base_url(supabase_url, "SUPABASE_URL")
        args.api = base_url(args.api, "--api")
        password = account_password(args.email)

        def authenticate():
            return login(post, auth_url, key, args.email, password)

        run_questions(
            args, questions, post, sleep, monotonic, authenticate, key, password
        )
    except (RunError, OSError, UnicodeError) as error:
        print(
            f"ERROR: {error}"
            if isinstance(error, RunError)
            else "ERROR: Could not read the env file or create/write the results file."
        )
        return 1

    if args.no_score:
        return 0
    scorer_args = ["--results", str(args.out), "--questions", str(args.questions)]
    if args.show_answers:
        scorer_args.append("--show-answers")
    return score.main(scorer_args)


if __name__ == "__main__":
    raise SystemExit(main())
