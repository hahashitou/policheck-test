import argparse
import json
from typing import Tuple
from urllib import error, request


# Update this value if the target Function App changes.
DEFAULT_BASE_URL = "https://func-policheck-junting-9693.azurewebsites.net"


def _normalize_route(route: str, default_route: str) -> str:
    value = (route or default_route).strip()
    if not value.startswith("/"):
        return f"/{value}"
    return value


def _send_get_request(url: str, timeout_seconds: int) -> Tuple[int, str]:
    req = request.Request(
        url=url,
        headers={"Accept": "application/json"},
        method="GET",
    )
    try:
        with request.urlopen(req, timeout=max(timeout_seconds, 1)) as response:
            response_body = response.read().decode("utf-8", errors="replace")
            return response.status, response_body
    except error.HTTPError as http_err:
        response_body = http_err.read().decode("utf-8", errors="replace")
        return http_err.code, response_body
    except error.URLError as url_err:
        raise RuntimeError(f"Request failed for '{url}': {url_err.reason}") from url_err


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify deployed token endpoint after publish.",
    )
    parser.add_argument(
        "--token-route",
        default="/api/policheck/token",
        help="Route path for token endpoint.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Request timeout in seconds.",
    )

    args = parser.parse_args()

    base_url = DEFAULT_BASE_URL.strip().rstrip("/")
    token_route = _normalize_route(args.token_route, "/api/policheck/token")
    token_url = f"{base_url}{token_route}"

    print(f"Base URL: {base_url}")
    print(f"Token URL: {token_url}")

    status, body = _send_get_request(url=token_url, timeout_seconds=args.timeout)
    print(f"\n[token] HTTP {status}")

    try:
        payload = json.loads(body)
        access_token = payload.get("access_token")
        if isinstance(access_token, str) and access_token:
            print("[token] access_token (full):")
            print(access_token)
        else:
            print(body)
    except json.JSONDecodeError:
        print(body)

    token_ok = status == 200
    print(f"\nOverall: {'PASS' if token_ok else 'FAIL'}")
    return 0 if token_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())