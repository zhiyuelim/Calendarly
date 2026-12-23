import os

# msal ships no type information
import msal  # type: ignore[import-untyped]
import requests

from config import CACHE_FILE

SCOPES = ["Calendars.ReadWrite"]
AUTHORITY = "https://login.microsoftonline.com/consumers"
AUTH_EXCEPTIONS = (requests.exceptions.RequestException, RuntimeError)

# module-level variables for single sign in
_app = None
_cache = None


def get_token() -> str:
    # global to allow function to assign to module level variables
    global _app
    global _cache
    client_id = os.environ.get("GRAPH_CLIENT_ID")
    if (
        not client_id or client_id == "your-client-id-here"
    ):  # shield against a poor GRAPH_CLIENT_ID setup in .env
        raise RuntimeError("GRAPH_CLIENT_ID not set up properly.")
    if _app is None:  # build the app
        cache = msal.SerializableTokenCache()
        if os.path.exists(CACHE_FILE):
            try:  # shields against a poorly set up token-cache
                with open(CACHE_FILE, encoding="utf-8") as f:
                    cache.deserialize(f.read())
            except (ValueError, OSError):
                cache = msal.SerializableTokenCache()
                print("Saved sign-in was unreadable; you'll need to sign in again")
        _cache = cache
        try:  # shields against a bad response (non-JSON page or 4xx)
            app = msal.PublicClientApplication(
                client_id, authority=AUTHORITY, token_cache=cache
            )
        except (ValueError, KeyError) as e:
            raise RuntimeError(
                f"Microsoft sign-in setup failed (Check your internet connection or any Wi-Fi login page): {e}"
            ) from e
        _app = app

    result = None
    try:  # shields against token requests getting a non json response
        accounts = _app.get_accounts()
        if accounts:
            result = _app.acquire_token_silent(SCOPES, account=accounts[0])

        if not result:
            flow = _app.initiate_device_flow(scopes=SCOPES)
            if "user_code" not in flow:
                error = flow.get("error") or "unknown"
                description = flow.get("error_description") or "unknown"

                raise RuntimeError(
                    f"Failed to create device flow. Error: {error}, Description: {description}"
                )
            print(flow["message"])
            result = _app.acquire_token_by_device_flow(flow)
    except (ValueError, KeyError) as e:
        raise RuntimeError(
            f"Microsoft sign-in request failed (Check your internet connection or any Wi-Fi login page): {e}"
        ) from e

    if _cache.has_state_changed:
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                f.write(_cache.serialize())
        except (ValueError, OSError):
            print("Couldn't save sign-in; you may need to sign in again next time")

    if "access_token" not in result:
        error = result.get("error") or "Unknown Error"
        description = result.get("error_description") or "Unknown Error Description"
        raise RuntimeError(
            f"Could not successfully get access token. Error: {error}, Description: {description}"
        )
    return result["access_token"]
