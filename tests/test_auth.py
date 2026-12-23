import pytest

import auth


def auth_setup(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "_app", None)
    monkeypatch.setattr(auth, "_cache", None)
    monkeypatch.setattr(auth, "CACHE_FILE", tmp_path / "token_cache.json")


def test_missing_client_id(monkeypatch, tmp_path):
    auth_setup(monkeypatch, tmp_path)
    monkeypatch.delenv("GRAPH_CLIENT_ID", raising=False)
    with pytest.raises(RuntimeError, match="GRAPH_CLIENT_ID not set up properly"):
        auth.get_token()


def test_placeholder_client_id(monkeypatch, tmp_path):
    auth_setup(monkeypatch, tmp_path)
    monkeypatch.setenv("GRAPH_CLIENT_ID", "your-client-id-here")
    with pytest.raises(RuntimeError, match="GRAPH_CLIENT_ID not set up properly"):
        auth.get_token()


def test_app_build_fails(monkeypatch, tmp_path):
    auth_setup(monkeypatch, tmp_path)
    monkeypatch.setenv("GRAPH_CLIENT_ID", "123123")

    def raise_error(*args, **kwargs):
        raise ValueError("fake build failure")

    monkeypatch.setattr(auth.msal, "PublicClientApplication", raise_error)
    with pytest.raises(RuntimeError) as exc_info:
        auth.get_token()

    assert isinstance(exc_info.value.__cause__, ValueError)
    assert str(exc_info.value.__cause__) == "fake build failure"
    assert (
        str(exc_info.value)
        == "Microsoft sign-in setup failed (Check your internet connection or any Wi-Fi login page): fake build failure"
    )


class FailingApp:
    def get_accounts(self):
        raise ValueError("fake token request failure")


def test_failed_token_request(monkeypatch, tmp_path):
    auth_setup(monkeypatch, tmp_path)
    monkeypatch.setenv("GRAPH_CLIENT_ID", "123123")

    def fake_app(*args, **kwargs):
        return FailingApp()

    monkeypatch.setattr(auth.msal, "PublicClientApplication", fake_app)
    with pytest.raises(RuntimeError) as exc_info:
        auth.get_token()

    assert isinstance(exc_info.value.__cause__, ValueError)
    assert str(exc_info.value.__cause__) == "fake token request failure"
    assert (
        str(exc_info.value)
        == "Microsoft sign-in request failed (Check your internet connection or any Wi-Fi login page): fake token request failure"
    )


class NoTokenApp:
    def get_accounts(self):
        return []

    def initiate_device_flow(self, *args, **kwargs):
        return {"user_code": "flow code", "message": "flow message"}

    def acquire_token_by_device_flow(self, *args, **kwargs):
        return {
            "error": "failed flow error",
            "error_description": "failed flow description",
        }


def test_no_access_token(monkeypatch, tmp_path):
    auth_setup(monkeypatch, tmp_path)
    monkeypatch.setenv("GRAPH_CLIENT_ID", "123123")

    def no_token(*args, **kwargs):
        return NoTokenApp()

    monkeypatch.setattr(auth.msal, "PublicClientApplication", no_token)
    with pytest.raises(RuntimeError) as exc_info:
        auth.get_token()

    assert (
        str(exc_info.value)
        == "Could not successfully get access token. Error: failed flow error, Description: failed flow description"
    )


class NoFlowApp:
    def get_accounts(self):
        return []

    def initiate_device_flow(self, *args, **kwargs):
        return {"error": "fake error", "error_description": "fake description"}


def test_device_flow_fails(monkeypatch, tmp_path):
    auth_setup(monkeypatch, tmp_path)
    monkeypatch.setenv("GRAPH_CLIENT_ID", "123123")

    def no_code(*args, **kwargs):
        return NoFlowApp()

    monkeypatch.setattr(auth.msal, "PublicClientApplication", no_code)
    with pytest.raises(RuntimeError) as exc_info:
        auth.get_token()

    assert (
        str(exc_info.value)
        == "Failed to create device flow. Error: fake error, Description: fake description"
    )
