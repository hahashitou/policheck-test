import json
import os
from datetime import datetime, timezone

from azure.identity import DefaultAzureCredential


def _load_client_id(settings_file: str = "local.settings.json") -> str:
    client_id = os.getenv("POLICHECK_CLIENT_ID", "").strip()
    if client_id:
        return client_id

    if os.path.exists(settings_file):
        with open(settings_file, "r", encoding="utf-8") as f:
            values = json.load(f).get("Values", {})
        client_id = str(values.get("POLICHECK_CLIENT_ID", "")).strip()

    return client_id


def get_policheck_token_via_default_credential(settings_file: str = "local.settings.json"):
    client_id = _load_client_id(settings_file)
    if not client_id:
        raise ValueError("Missing POLICHECK_CLIENT_ID (set env var or local.settings.json).")

    scope = f"api://{client_id}/.default"
    access_token = DefaultAzureCredential().get_token(scope)
    return access_token, scope


def main() -> None:
    access_token, scope = get_policheck_token_via_default_credential()
    result = {
        "token_type": "Bearer",
        "scope": scope,
        "expires_on": access_token.expires_on,
        "expires_at_utc": datetime.fromtimestamp(
            access_token.expires_on,
            tz=timezone.utc,
        ).isoformat(),
        "access_token": access_token.token,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
