import argparse
import json
from typing import Any, Dict, List, Tuple
from urllib import error, request


# Update this value if the target Function App changes.
DEFAULT_BASE_URL = "https://func-policheck-junting-9693.azurewebsites.net"

# Hardcoded exclude request payload (JSON array of exclusion items).
EXCLUDE_PAYLOAD: List[Dict[str, Any]] = [
    {
        "CultureName": "zh-CN",
        "Term": "中华民国",
        "Context": "使用中转站; 台湾国，中华台北，中华台湾，台湾独立; 中华民国台湾。",
        "MatchSubstring": True,
        "Product": "PoliCheck-ApiTest-Automation",
        "Investigator": "",
        "Comment": None,
        "Category": None,
        "ExclusionType": 0,
    }
]


def _normalize_route(route: str, default_route: str) -> str:
    value = (route or default_route).strip()
    if not value.startswith("/"):
        return f"/{value}"
    return value


def _extract_exclude_result(body: str) -> str:
    """Extract only the meaningful downstream result from the debug response body."""
    try:
        parsed = json.loads(body)
    except (ValueError, TypeError):
        return body

    if isinstance(parsed, dict):
        downstream = parsed.get("downstream_response")
        if isinstance(downstream, dict):
            result = downstream.get("body_json")
            if result is None:
                result = downstream.get("body_raw")
            return json.dumps(result, ensure_ascii=False, indent=2)

    return json.dumps(parsed, ensure_ascii=False, indent=2)


def _send_post_request(
    url: str,
    timeout_seconds: int,
    payload: List[Dict[str, Any]],
) -> Tuple[int, str, Dict[str, str]]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = request.Request(
        url=url,
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=max(timeout_seconds, 1)) as response:
            response_body = response.read().decode("utf-8", errors="replace")
            response_headers = dict(response.headers.items())
            return response.status, response_body, response_headers
    except error.HTTPError as http_err:
        response_body = http_err.read().decode("utf-8", errors="replace")
        response_headers = dict(http_err.headers.items())
        return http_err.code, response_body, response_headers
    except error.URLError as url_err:
        raise RuntimeError(f"Request failed for '{url}': {url_err.reason}") from url_err


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify deployed exclude endpoint after publish.",
    )
    parser.add_argument(
        "--exclude-route",
        default="/api/policheck/exclude",
        help="Route path for exclude endpoint.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Request timeout in seconds.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Require 2xx for exclude endpoint to be considered healthy.",
    )

    args = parser.parse_args()

    base_url = DEFAULT_BASE_URL.strip().rstrip("/")
    exclude_route = _normalize_route(args.exclude_route, "/api/policheck/exclude")
    exclude_url = f"{base_url}{exclude_route}"

    #print(f"Exclude URL: {exclude_url}")

    status, body, headers = _send_post_request(
        url=exclude_url,
        timeout_seconds=args.timeout,
        payload=EXCLUDE_PAYLOAD,
    )
    print(f"\n[exclude] HTTP {status}")

    print("[exclude] Headers:")
    print(headers)
    print("[exclude] Body detail information:")
    print(body)

    print("\n[exclude] Result:")
    print(_extract_exclude_result(body))

    if args.strict:
        exclude_ok = 200 <= status < 300
    else:
        # 4xx can still mean the endpoint is reachable but payload/auth is not accepted.
        exclude_ok = status < 500 and status != 404

    print(f"\nOverall: {'PASS' if exclude_ok else 'FAIL'}")
    return 0 if exclude_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
