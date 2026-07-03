import json
import logging
from datetime import datetime, timezone
import uuid

import azure.functions as func
import requests

from policheck_helpers import (
    _build_exclude_debug_response,
    _build_scan_debug_response,
    _exclude_path,
    _get_http_session,
    _get_policheck_token,
    _missing_settings,
    _normalize_exclude_body,
    _normalize_scan_body,
    _required_settings,
    _scan_path,
    _timeout_seconds,
)

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)


@app.route(route="policheck/scan", methods=["POST"])
def policheck_scan(req: func.HttpRequest) -> func.HttpResponse:
    settings = _required_settings()
    missing = _missing_settings(settings)
    if missing:
        return func.HttpResponse(
            f"Missing app settings: {', '.join(missing)}",
            status_code=500,
        )

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            "Request body must be valid JSON.",
            status_code=400,
        )

    normalized_body, body_error = _normalize_scan_body(body)
    if body_error:
        return func.HttpResponse(
            body_error,
            status_code=400,
        )

    try:
        access_token, _ = _get_policheck_token(settings)
        correlation_id = str(uuid.uuid4())
        downstream_url = f"{settings['POLICHECK_API_BASE_URL']}{_scan_path()}"

        response = _get_http_session().post(
            downstream_url,
            headers={
                "Authorization": f"Bearer {access_token.token}",
                "Content-Type": "application/json",
                "RequestSource": "PSOTGO Service",
                "CorrelationId": correlation_id,
            },
            json=normalized_body,
            timeout=_timeout_seconds(),
        )

        debug_response = _build_scan_debug_response(
            downstream_url=downstream_url,
            correlation_id=correlation_id,
            request_payload=normalized_body,
            response=response,
        )

        logging.info(
            "PoliCheck scan downstream response details: %s",
            json.dumps(debug_response, ensure_ascii=False),
        )

        return func.HttpResponse(
            body=json.dumps(debug_response, ensure_ascii=False),
            status_code=response.status_code,
            mimetype="application/json",
        )
    except requests.RequestException:
        logging.exception("Failed to call PoliCheck API.")
        return func.HttpResponse(
            "Failed to call PoliCheck API.",
            status_code=502,
        )
    except Exception:
        logging.exception("Unhandled error while processing scan request.")
        return func.HttpResponse(
            "Internal server error.",
            status_code=500,
        )


@app.route(route="policheck/exclude", methods=["POST"])
def policheck_exclude(req: func.HttpRequest) -> func.HttpResponse:
    settings = _required_settings()
    missing = _missing_settings(settings)
    if missing:
        return func.HttpResponse(
            f"Missing app settings: {', '.join(missing)}",
            status_code=500,
        )

    try:
        body = req.get_json()
    except ValueError:
        return func.HttpResponse(
            "Request body must be valid JSON.",
            status_code=400,
        )

    normalized_body, body_error = _normalize_exclude_body(body)
    if body_error:
        return func.HttpResponse(
            body_error,
            status_code=400,
        )

    try:
        access_token, _ = _get_policheck_token(settings)
        correlation_id = str(uuid.uuid4())
        downstream_url = f"{settings['POLICHECK_API_BASE_URL']}{_exclude_path()}"

        response = _get_http_session().post(
            downstream_url,
            headers={
                "Authorization": f"Bearer {access_token.token}",
                "Content-Type": "application/json"
            },
            json=normalized_body,
            timeout=_timeout_seconds(),
        )

        debug_response = _build_exclude_debug_response(
            downstream_url=downstream_url,
            correlation_id=correlation_id,
            request_payload=normalized_body,
            response=response,
        )

        logging.info(
            "PoliCheck exclude downstream response details: %s",
            json.dumps(debug_response, ensure_ascii=False),
        )

        return func.HttpResponse(
            body=json.dumps(debug_response, ensure_ascii=False),
            status_code=response.status_code,
            mimetype="application/json",
        )
    except requests.RequestException:
        logging.exception("Failed to call PoliCheck API.")
        return func.HttpResponse(
            "Failed to call PoliCheck API.",
            status_code=502,
        )
    except Exception:
        logging.exception("Unhandled error while processing exclude request.")
        return func.HttpResponse(
            "Internal server error.",
            status_code=500,
        )


@app.route(route="policheck/token", methods=["GET"])
def policheck_token(req: func.HttpRequest) -> func.HttpResponse:
    settings = _required_settings()
    missing = _missing_settings(settings)
    if missing:
        return func.HttpResponse(
            f"Missing app settings: {', '.join(missing)}",
            status_code=500,
        )

    try:
        access_token, scope = _get_policheck_token(settings)
        body = {
            "token_type": "Bearer",
            "scope": scope,
            "expires_on": access_token.expires_on,
            "expires_at_utc": datetime.fromtimestamp(
                access_token.expires_on,
                tz=timezone.utc,
            ).isoformat(),
            "access_token": access_token.token,
        }
        return func.HttpResponse(
            body=json.dumps(body, ensure_ascii=False),
            status_code=200,
            mimetype="application/json",
        )
    except Exception:
        logging.exception("Unhandled error while getting PoliCheck token.")
        return func.HttpResponse(
            "Internal server error.",
            status_code=500,
        )
