import argparse
import json
from pathlib import Path
from typing import Any, Dict, Tuple
from urllib import error, request


# Update this value if the target Function App changes.
DEFAULT_BASE_URL = "https://func-policheck-junting-9693.azurewebsites.net"


def _normalize_route(route: str, default_route: str) -> str:
    value = (route or default_route).strip()
    if not value.startswith("/"):
        return f"/{value}"
    return value


def _read_scan_payload(payload_file: str | None) -> Dict[str, Any]:
    if not payload_file:
        return {
            "CultureName": "French",
            "Severity": 15,
            "TermClass": 63,
            "SearchStrings": [
                "String 1",
                "String Taiwan 2",
            ],
            "Products": [
                "Product1-Team1",
            ],
        }

    payload_path = Path(payload_file)
    with payload_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _send_post_request(
    url: str,
    timeout_seconds: int,
    payload: Dict[str, Any],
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
        description="Verify deployed scan endpoint after publish.",
    )
    parser.add_argument(
        "--scan-route",
        default="/api/policheck/scan",
        help="Route path for scan endpoint.",
    )
    parser.add_argument(
        "--scan-payload-file",
        default="",
        help="Optional JSON file to use as scan request payload.",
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
        help="Require 2xx for scan endpoint to be considered healthy.",
    )

    args = parser.parse_args()

    base_url = DEFAULT_BASE_URL.strip().rstrip("/")
    scan_route = _normalize_route(args.scan_route, "/api/policheck/scan")
    scan_url = f"{base_url}{scan_route}"

    print(f"Base URL: {base_url}")
    print(f"Scan URL: {scan_url}")

    payload = _read_scan_payload(args.scan_payload_file)
    status, body, headers = _send_post_request(
        url=scan_url,
        timeout_seconds=args.timeout,
        payload=payload,
    )
    print(f"\n[scan] HTTP {status}")
    print("[scan] Headers:")
    print(headers)
    print("[scan] Body:")
    print(body)

    if args.strict:
        scan_ok = 200 <= status < 300
    else:
        # 4xx can still mean the endpoint is reachable but payload/auth is not accepted.
        scan_ok = status < 500 and status != 404

    print(f"\nOverall: {'PASS' if scan_ok else 'FAIL'}")
    return 0 if scan_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())