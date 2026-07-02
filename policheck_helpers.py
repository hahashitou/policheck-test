import os
import threading
from typing import Any

import requests
from azure.identity import (
    ClientAssertionCredential,
    ManagedIdentityCredential,
)


def _required_settings() -> dict:
    return {
        "TENANT_ID": os.getenv("TENANT_ID", "").strip(),
        "APP_CLIENT_ID": os.getenv("APP_CLIENT_ID", "").strip(),
        "MANAGED_IDENTITY_CLIENT_ID": os.getenv("MANAGED_IDENTITY_CLIENT_ID", "").strip(),
        "POLICHECK_CLIENT_ID": os.getenv("POLICHECK_CLIENT_ID", "").strip(),
        "POLICHECK_API_BASE_URL": os.getenv("POLICHECK_API_BASE_URL", "").strip().rstrip("/"),
    }


def _missing_settings(settings: dict) -> list:
    return [key for key, value in settings.items() if not value]


def _scan_path() -> str:
    path = os.getenv("POLICHECK_SCAN_PATH", "/api/scan").strip()
    if not path.startswith("/"):
        return f"/{path}"
    return path


_http_session: requests.Session | None = None
_http_session_lock = threading.Lock()


def _get_http_session() -> requests.Session:
    global _http_session
    if _http_session is None:
        with _http_session_lock:
            if _http_session is None:
                _http_session = requests.Session()
    return _http_session


def _timeout_seconds() -> int:
    raw = os.getenv("REQUEST_TIMEOUT_SECONDS", "30").strip()
    try:
        timeout = int(raw)
        return max(timeout, 1)
    except ValueError:
        return 30


def _validate_string_list(
    value: Any, field_name: str, allow_empty: bool = False
) -> tuple[list[str] | None, str | None]:
    if not isinstance(value, list):
        return None, f"'{field_name}' must be an array of strings."
    if not value and not allow_empty:
        return None, f"'{field_name}' must be a non-empty array of strings."

    normalized_values: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            return None, f"'{field_name}' must contain only non-empty strings."
        normalized_values.append(item)

    return normalized_values, None


def _normalize_scan_body(body: Any) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(body, dict):
        return None, "Request body must be a JSON object."

    required_fields = [
        "CultureName",
        "Severity",
        "TermClass",
        "SearchStrings",
        "Products",
    ]
    missing_fields = [field for field in required_fields if field not in body]
    if missing_fields:
        return (
            None,
            f"Request body is missing required fields: {', '.join(missing_fields)}",
        )

    culture_name = body.get("CultureName")
    if not isinstance(culture_name, str) or not culture_name.strip():
        return None, "'CultureName' must be a non-empty string."

    severity = body.get("Severity")
    if not isinstance(severity, int) or isinstance(severity, bool):
        return None, "'Severity' must be an integer."

    term_class = body.get("TermClass")
    if not isinstance(term_class, int) or isinstance(term_class, bool):
        return None, "'TermClass' must be an integer."

    search_strings, error_message = _validate_string_list(body.get("SearchStrings"), "SearchStrings")
    if error_message:
        return None, error_message

    products, error_message = _validate_string_list(body.get("Products"), "Products", allow_empty=True)
    if error_message:
        return None, error_message

    normalized_body = {
        "CultureName": culture_name,
        "Severity": severity,
        "TermClass": term_class,
        "SearchStrings": search_strings,
        "Products": products,
    }
    return normalized_body, None


def _build_scan_debug_response(
    downstream_url: str,
    correlation_id: str,
    request_payload: dict[str, Any],
    response: requests.Response,
) -> dict[str, Any]:
    parsed_response_json = None
    try:
        parsed_response_json = response.json()
    except ValueError:
        parsed_response_json = None

    return {
        "request": {
            "url": downstream_url,
            "headers": {
                "Content-Type": "application/json",
                "RequestSource": "PSOTGO Service",
                "CorrelationId": correlation_id,
            },
            "body": request_payload,
        },
        "downstream_response": {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "body_raw": response.text,
            "body_json": parsed_response_json,
        },
    }


def _create_assertion_credential(settings: dict) -> ClientAssertionCredential:
    msi_credential = ManagedIdentityCredential(client_id=settings["MANAGED_IDENTITY_CLIENT_ID"])

    def _get_assertion() -> str:
        # Only MSI + FIC is used; no Azure CLI login flow.
        return msi_credential.get_token("api://AzureADTokenExchange/.default").token

    return ClientAssertionCredential(
        tenant_id=settings["TENANT_ID"],
        client_id=settings["APP_CLIENT_ID"],
        func=_get_assertion,
    )


def _policheck_scope(settings: dict) -> str:
    return f"api://{settings['POLICHECK_CLIENT_ID']}/.default"


_credential_cache: dict[str, ClientAssertionCredential] = {}
_credential_cache_lock = threading.Lock()


def _get_or_create_credential(settings: dict) -> ClientAssertionCredential:
    key = ":".join(
        [
            settings["TENANT_ID"],
            settings["APP_CLIENT_ID"],
            settings["MANAGED_IDENTITY_CLIENT_ID"],
        ]
    )
    credential = _credential_cache.get(key)
    if credential is None:
        with _credential_cache_lock:
            credential = _credential_cache.get(key)
            if credential is None:
                credential = _create_assertion_credential(settings)
                _credential_cache[key] = credential
    return credential


def _get_policheck_token(settings: dict):
    credential = _get_or_create_credential(settings)
    scope = _policheck_scope(settings)
    return credential.get_token(scope), scope
