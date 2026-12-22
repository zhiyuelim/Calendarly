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
