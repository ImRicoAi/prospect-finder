#!/usr/bin/env python3
"""Prospect Finder CLI powered by Hunter.io."""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
from pathlib import Path
from typing import Any
from urllib import error, parse, request

API_URL = "https://api.hunter.io/v2/domain-search"
DEFAULT_TIMEOUT = 12
DEFAULT_LIMIT = 10
CONFIG_PATH = Path.home() / ".config" / "hunter" / "api_key.env"
VALID_TYPES = ("local-biz", "coach", "saas")


class ProspectFinderError(RuntimeError):
    """Raised when the CLI cannot complete its request."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="prospect-finder",
        description=(
            "Find business email prospects using Hunter.io. "
            "Pass either a domain directly or a company name to infer a likely domain."
        ),
        epilog=(
            "API key sources, in order: HUNTER_API_KEY environment variable, "
            "~/.config/hunter/api_key.env"
        ),
    )
    target_group = parser.add_mutually_exclusive_group(required=True)
    target_group.add_argument(
        "--domain",
        help="Target company domain, for example acme.com",
    )
    target_group.add_argument(
        "--company",
        help="Company name used to infer a likely domain before querying Hunter",
    )
    parser.add_argument(
        "--type",
        required=True,
        choices=VALID_TYPES,
        help="Prospecting profile to guide domain inference: local-biz, coach, or saas",
    )
    parser.add_argument(
        "--output",
        help="Write formatted JSON output to this file instead of stdout only",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"Maximum number of email records to request from Hunter (default: {DEFAULT_LIMIT})",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Network timeout in seconds for all HTTP requests (default: {DEFAULT_TIMEOUT})",
    )
    return parser.parse_args()


def load_api_key() -> str:
    env_value = os.getenv("HUNTER_API_KEY", "").strip()
    if env_value:
        return env_value

    if CONFIG_PATH.exists():
        for raw_line in CONFIG_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() == "HUNTER_API_KEY":
                return value.strip().strip("'\"")

    raise ProspectFinderError(
        "Hunter API key not found. Set HUNTER_API_KEY or create "
        f"{CONFIG_PATH} with HUNTER_API_KEY=\"your_key\"."
    )


def normalize_domain(value: str) -> str:
    cleaned = value.strip().lower()
    cleaned = re.sub(r"^https?://", "", cleaned)
    cleaned = cleaned.split("/", 1)[0]
    cleaned = cleaned.removeprefix("www.")
    if not cleaned or "." not in cleaned:
        raise ProspectFinderError(f"Invalid domain value: {value!r}")
    return cleaned


def company_to_keywords(company: str) -> list[str]:
    lowered = company.lower()
    lowered = re.sub(r"[^\w\s-]", " ", lowered)
    lowered = re.sub(
        r"\b(inc|llc|ltd|co|company|corp|corporation|studio|group|agency|solutions)\b",
        " ",
        lowered,
    )
    lowered = re.sub(r"\s+", " ", lowered).strip()
    if not lowered:
        raise ProspectFinderError("Company name is too vague to infer a domain.")

    tokens = [token for token in lowered.split(" ") if token]
    collapsed = "".join(tokens)
    hyphenated = "-".join(tokens)
    return list(dict.fromkeys(filter(None, [collapsed, hyphenated])))


def candidate_tlds(prospect_type: str) -> list[str]:
    if prospect_type == "saas":
        return [".com", ".io", ".co", ".app", ".ai"]
    if prospect_type == "coach":
        return [".com", ".co", ".net"]
    return [".com", ".net", ".org"]


def probe_domain(domain: str, timeout: float) -> bool:
    try:
        with socket.create_connection((domain, 443), timeout=timeout):
            return True
    except OSError:
        return False


def infer_domain(company: str, prospect_type: str, timeout: float) -> str:
    candidates: list[str] = []
    for keyword in company_to_keywords(company):
        for tld in candidate_tlds(prospect_type):
            candidates.append(f"{keyword}{tld}")

    for domain in candidates:
        if probe_domain(domain, timeout):
            return domain

    return candidates[0]


def fetch_json(url: str, timeout: float) -> dict[str, Any]:
    req = request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "prospect-finder/1.0",
        },
        method="GET",
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            charset = response.headers.get_content_charset("utf-8")
            payload = response.read().decode(charset)
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise ProspectFinderError(
            f"Hunter API request failed with HTTP {exc.code}: {body}"
        ) from exc
    except error.URLError as exc:
        raise ProspectFinderError(f"Network error while contacting Hunter API: {exc}") from exc
    except TimeoutError as exc:
        raise ProspectFinderError("Hunter API request timed out.") from exc

    try:
        return json.loads(payload)
    except json.JSONDecodeError as exc:
        raise ProspectFinderError("Hunter API returned invalid JSON.") from exc


def build_output(
    api_data: dict[str, Any],
    query_domain: str | None,
    company: str | None,
    resolved_domain: str,
    prospect_type: str,
) -> dict[str, Any]:
    data = api_data.get("data", {})
    emails = data.get("emails", [])
    return {
        "query": {
            "company": company,
            "domain": query_domain,
            "resolved_domain": resolved_domain,
            "type": prospect_type,
        },
        "meta": {
            "source": "Hunter.io Domain Search API",
            "organization": data.get("organization"),
            "disposable": data.get("disposable"),
            "webmail": data.get("webmail"),
            "pattern": data.get("pattern"),
            "emails_returned": len(emails),
        },
        "emails": [
            {
                "value": item.get("value"),
                "type": item.get("type"),
                "confidence": item.get("confidence"),
                "first_name": item.get("first_name"),
                "last_name": item.get("last_name"),
                "position": item.get("position"),
                "department": item.get("department"),
                "seniority": item.get("seniority"),
                "linkedin": item.get("linkedin"),
                "phone_number": item.get("phone_number"),
            }
            for item in emails
        ],
    }


def write_output(payload: dict[str, Any], output_path: str | None) -> None:
    rendered = json.dumps(payload, indent=2, sort_keys=False)
    if output_path:
        path = Path(output_path).expanduser()
        path.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


def main() -> int:
    args = parse_args()

    if args.limit < 1 or args.limit > 100:
        print("error: --limit must be between 1 and 100", file=sys.stderr)
        return 2
    if args.timeout <= 0:
        print("error: --timeout must be greater than 0", file=sys.stderr)
        return 2

    try:
        api_key = load_api_key()
        resolved_domain = (
            normalize_domain(args.domain)
            if args.domain
            else infer_domain(args.company, args.type, args.timeout)
        )
        query = parse.urlencode(
            {
                "domain": resolved_domain,
                "limit": args.limit,
                "api_key": api_key,
            }
        )
        api_data = fetch_json(f"{API_URL}?{query}", timeout=args.timeout)
        output = build_output(
            api_data=api_data,
            query_domain=args.domain,
            company=args.company,
            resolved_domain=resolved_domain,
            prospect_type=args.type,
        )
        write_output(output, args.output)
        return 0
    except ProspectFinderError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: unable to write output: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
