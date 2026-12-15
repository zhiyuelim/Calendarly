import os
from pathlib import Path

import msal
import requests

SCOPES = ["Calendars.ReadWrite"]
AUTHORITY = "https://login.microsoftonline.com/consumers"
CACHE_FILE = Path(__file__).parent / "token_cache.json"
AUTH_EXCEPTIONS = (requests.exceptions.RequestException, RuntimeError)


def get_token():
    CLIENT_ID = os.environ["GRAPH_CLIENT_ID"]
    cache = msal.SerializableTokenCache()
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r") as f:
                cache.deserialize(f.read())
        except (ValueError, OSError):
            cache = msal.SerializableTokenCache()
            print("Saved sign-in was unreadable; you'll need to sign in again")

    app = msal.PublicClientApplication(
        CLIENT_ID, authority=AUTHORITY, token_cache=cache
    )

    result = None
    accounts = app.get_accounts()
    if accounts:
        result = app.acquire_token_silent(SCOPES, account=accounts[0])

    if not result:
        flow = app.initiate_device_flow(scopes=SCOPES)
        if "user_code" not in flow:
            error = flow.get("error") or "unknown"
            description = flow.get("error_description") or "unknown"

            raise RuntimeError(
                f"Failed to create device flow. Error: {error}, Description: {description}."
            )
        print(flow["message"])
        result = app.acquire_token_by_device_flow(flow)

    if cache.has_state_changed:
        try:
            with open(CACHE_FILE, "w") as f:
                f.write(cache.serialize())
        except (ValueError, OSError):
            print("Couldn't save sign-in; you may need to sign in again next time")

    if "access_token" not in result:
        description = result.get("error_description") or "Unknown Error"
        raise RuntimeError(description)
    return result["access_token"]
