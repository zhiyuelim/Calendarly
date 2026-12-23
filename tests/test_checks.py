import requests

import checks


def test_placeholder_graph_id(monkeypatch, capsys):
    monkeypatch.setenv("GRAPH_CLIENT_ID", "your-client-id-here")

    result = checks.check_settings()
    out = capsys.readouterr().out

    assert result is False
    assert (
        out
        == "GRAPH_CLIENT_ID is set to the placeholder value. Please set it to your actual client ID.\n"
    )


def test_unset_graph_id(monkeypatch, capsys):
    monkeypatch.delenv("GRAPH_CLIENT_ID", raising=False)

    result = checks.check_settings()
    out = capsys.readouterr().out

    assert result is False
    assert (
        out == "GRAPH_CLIENT_ID is not set. Please set it to your actual client ID.\n"
    )


def test_graph_id_success(monkeypatch, capsys):
    monkeypatch.setenv("GRAPH_CLIENT_ID", "some_id")

    result = checks.check_settings()
    out = capsys.readouterr().out

    assert result is True
    assert out == ""


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data
        self.text = str(data)

    def json(self):
        if isinstance(self._data, str):
            raise ValueError("Fake non-JSON body")
        return self._data


def fake_ollama(monkeypatch, response):
    calls = []

    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(checks.requests, "get", fake_get)
    monkeypatch.setattr(checks, "MODEL", "test_model")
    return calls


def test_ollama_request_exception(monkeypatch, capsys):
    calls = fake_ollama(
        monkeypatch, requests.exceptions.ConnectionError("some message")
    )

    result = checks.check_ollama("http://localhost:11434/api/chat")
    out = capsys.readouterr().out

    assert (
        out
        == "Error connecting to Ollama API at http://localhost:11434/api/tags. Please check the provided URL and your network connection.\n"
    )
    assert result is False
    assert len(calls) == 1
    assert calls == [("http://localhost:11434/api/tags", {"timeout": 5})]


def test_unsuccessful_read_ollama(monkeypatch, capsys):
    calls = fake_ollama(monkeypatch, FakeResponse(404, {"error": "response not found"}))

    result = checks.check_ollama("http://localhost:11434/api/chat")
    out = capsys.readouterr().out

    assert (
        out
        == "Error: Ollama API returned with status code: 404, with message: response not found.\n"
    )
    assert result is False
    assert len(calls) == 1
    assert calls == [("http://localhost:11434/api/tags", {"timeout": 5})]


def test_unsuccessful_read_ollama_nonjson(monkeypatch, capsys):
    calls = fake_ollama(monkeypatch, FakeResponse(404, "non-JSON body"))

    result = checks.check_ollama("http://localhost:11434/api/chat")
    out = capsys.readouterr().out

    assert (
        out
        == "Error: Ollama API returned with status code: 404, with message: non-JSON body.\n"
    )
    assert result is False
    assert len(calls) == 1
    assert calls == [("http://localhost:11434/api/tags", {"timeout": 5})]


def test_model_name_not_found(monkeypatch, capsys):
    calls = fake_ollama(
        monkeypatch,
        FakeResponse(200, {"models": [{"name": "installed"}, {"name": "correct"}]}),
    )

    result = checks.check_ollama("http://localhost:11434/api/chat")
    out = capsys.readouterr().out

    assert (
        out
        == "Error: Model test_model not found in Ollama API. Please check the model name and that it has been installed. Following are the installed models: installed, correct\n"
    )
    assert result is False
    assert len(calls) == 1
    assert calls == [("http://localhost:11434/api/tags", {"timeout": 5})]


def test_no_models_installed(monkeypatch, capsys):
    calls = fake_ollama(
        monkeypatch,
        FakeResponse(200, {"models": []}),
    )

    result = checks.check_ollama("http://localhost:11434/api/chat")
    out = capsys.readouterr().out

    assert (
        out
        == "Error: Model test_model not found in Ollama API. Please check the model name and that it has been installed. Following are the installed models: none\n"
    )
    assert result is False
    assert len(calls) == 1
    assert calls == [("http://localhost:11434/api/tags", {"timeout": 5})]


def test_response_bad_format(monkeypatch, capsys):
    calls = fake_ollama(
        monkeypatch,
        FakeResponse(
            200, {"models": [{"modelname": "installed"}, {"name": "test_model"}]}
        ),
    )

    result = checks.check_ollama("http://localhost:11434/api/chat")
    out = capsys.readouterr().out

    assert (
        out
        == "Error: Unexpected response format from Ollama API. Following is the raw response text: {'models': [{'modelname': 'installed'}, {'name': 'test_model'}]}\n"
    )
    assert result is False
    assert len(calls) == 1
    assert calls == [("http://localhost:11434/api/tags", {"timeout": 5})]


def test_check_ollama_pass(monkeypatch, capsys):
    calls = fake_ollama(
        monkeypatch,
        FakeResponse(200, {"models": [{"name": "installed"}, {"name": "test_model"}]}),
    )

    result = checks.check_ollama("http://localhost:11434/api/chat")
    out = capsys.readouterr().out

    assert out == ""
    assert result is True
    assert len(calls) == 1
    assert calls == [("http://localhost:11434/api/tags", {"timeout": 5})]


def test_good_graph_token(monkeypatch, capsys):
    monkeypatch.setattr(checks, "get_token", lambda: "fake_token")
    result = checks.check_graph()
    out = capsys.readouterr().out
    assert out == ""
    assert result is True


def test_request_exception(monkeypatch, capsys):
    def fake_request_except():
        raise requests.exceptions.RequestException("some error")

    monkeypatch.setattr(checks, "get_token", fake_request_except)
    result = checks.check_graph()
    out = capsys.readouterr().out
    assert out == "Error acquiring token from Microsoft Sign-in: some error\n"
    assert result is False


def test_runtime_error(monkeypatch, capsys):
    def fake_runtime():
        raise RuntimeError("some error")

    monkeypatch.setattr(checks, "get_token", fake_runtime)
    result = checks.check_graph()
    out = capsys.readouterr().out
    assert out == "Error acquiring token from Microsoft Sign-in: some error\n"
    assert result is False


def test_no_deadlines_id(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(checks, "DEADLINES_SUBSCRIPTION_ID", "")

    def fake_fetch_fail(start, end, cal_id):
        calls.append(cal_id)
        return None

    monkeypatch.setattr(checks, "fetch_outlook_events", fake_fetch_fail)

    checks.check_deadlines()
    out = capsys.readouterr().out
    assert calls == []
    assert out == ""


def test_valid_deadlines_id_good_result(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(checks, "DEADLINES_SUBSCRIPTION_ID", "12345")

    def fake_fetch(start, end, cal_id):
        calls.append(cal_id)
        return ["event1", "event2"]

    monkeypatch.setattr(checks, "fetch_outlook_events", fake_fetch)

    checks.check_deadlines()
    out = capsys.readouterr().out
    assert calls == ["12345"]
    assert out == ""


def test_unable_to_read_deadlines(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(checks, "DEADLINES_SUBSCRIPTION_ID", "12345")

    def fake_fetch_fail(start, end, cal_id):
        calls.append(cal_id)
        return None

    monkeypatch.setattr(checks, "fetch_outlook_events", fake_fetch_fail)

    checks.check_deadlines()
    out = capsys.readouterr().out
    assert calls == ["12345"]
    assert (
        out
        == "The deadlines calendar couldn't be read. Deadline lookups will likely fail until it's fixed. Please check DEADLINES_SUBSCRIPTION_ID in .env\n"
    )


def fake_run(monkeypatch, settings=True, ollama=True, graph=True):
    calls = []

    def fake_settings():
        calls.append("settings")
        return settings

    monkeypatch.setattr(checks, "check_settings", fake_settings)

    def fake_ollama(url):
        calls.append("ollama")
        return ollama

    monkeypatch.setattr(checks, "check_ollama", fake_ollama)

    def fake_graph():
        calls.append("graph")
        return graph

    monkeypatch.setattr(checks, "check_graph", fake_graph)

    def fake_deadlines():
        calls.append("deadlines")

    monkeypatch.setattr(checks, "check_deadlines", fake_deadlines)

    return calls


def test_run_settings_fail(monkeypatch, url="http://localhost:11434/api/chat"):
    calls = fake_run(monkeypatch, settings=False)

    result = checks.run_checks(url)
    assert result is False
    assert calls == ["settings"]


def test_run_ollama_fail(monkeypatch, url="http://localhost:11434/api/chat"):
    calls = fake_run(monkeypatch, ollama=False)

    result = checks.run_checks(url)
    assert result is False
    assert calls == ["settings", "ollama"]


def test_run_graph_fail(monkeypatch, url="http://localhost:11434/api/chat"):
    calls = fake_run(monkeypatch, graph=False)

    result = checks.run_checks(url)
    assert result is False
    assert calls == ["settings", "ollama", "graph"]


def test_all_pass(monkeypatch, url="http://localhost:11434/api/chat"):
    calls = fake_run(monkeypatch)

    result = checks.run_checks(url)
    assert result is True
    assert calls == ["settings", "ollama", "graph", "deadlines"]
