import tools_graph


def make_event(
    subject="Meeting", start=None, is_all_day=False, cancelled=False, show_as="busy"
):
    start = {} if start is None else {"dateTime": start}

    return {
        "subject": subject,
        "start": start,
        "isAllDay": is_all_day,
        "isCancelled": cancelled,
        "showAs": show_as,
    }


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data
        self.text = str(data)

    def json(self):
        if isinstance(self._data, str):
            raise ValueError("Fake non-JSON body")
        return self._data


def monkey_setup(monkeypatch, status_code=200, events=None, body=None):
    if events is None:
        events = []
    monkeypatch.setattr(tools_graph, "get_token", lambda: "fake_token")
    if body is None:
        body = {"value": events}

    def fake_get(*args, **kwargs):
        return FakeResponse(status_code, body)

    monkeypatch.setattr(tools_graph.requests, "get", fake_get)


def test_same_day_timed_display(monkeypatch):
    monkey_setup(monkeypatch, events=[make_event(start="2026-12-20T10:00:00.0000000")])
    assert tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    ) == ["Meeting at 10:00 Sunday"]


def test_graph_json_error(monkeypatch, capsys):
    monkey_setup(
        monkeypatch,
        status_code=500,
        body={
            "error": {
                "message": "Unexpected error with server",
                "code": "ErrorInternalServerError",
            }
        },
    )

    result = tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    )
    out = capsys.readouterr().out
    assert result is None
    assert "Code: ErrorInternalServerError" in out


def test_graph_non_json_error(monkeypatch, capsys):
    monkey_setup(
        monkeypatch,
        status_code=502,
        body="<html><head><title>502 Bad Gateway</title></head><body><h1>502 Bad Gateway</h1></body></html>",
    )
    result = tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    )
    out = capsys.readouterr().out
    assert result is None
    assert "Code: unknown" in out
    assert "502 Bad Gateway" in out


def test_cancelled_events(monkeypatch):
    monkey_setup(
        monkeypatch,
        events=[make_event(start="2026-12-20T10:00:00.0000000", cancelled=True)],
    )
    assert (
        tools_graph.fetch_outlook_events(
            "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
        )
        == []
    )


def test_free_skipped(monkeypatch):
    monkey_setup(
        monkeypatch,
        events=[make_event(start="2026-12-20T10:00:00.0000000", show_as="free")],
    )
    assert (
        tools_graph.fetch_outlook_events(
            "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00", skip_free=True
        )
        == []
    )


def test_free_default(monkeypatch):
    monkey_setup(
        monkeypatch,
        events=[make_event(start="2026-12-20T10:00:00.0000000", show_as="free")],
    )
    assert tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    ) == ["Meeting at 10:00 Sunday"]


def test_multiday_timed(monkeypatch):
    monkey_setup(
        monkeypatch,
        events=[make_event(start="2026-12-19T22:00:00.0000000")],
    )
    assert tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    ) == ["Meeting at 22:00 on Saturday, 19/12/2026 (still ongoing)"]


def test_all_day_same_day(monkeypatch):
    monkey_setup(
        monkeypatch,
        events=[make_event(start="2026-12-20T00:00:00.0000000", is_all_day=True)],
    )
    assert tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    ) == ["Meeting (All day)"]


def test_all_day_earlier_start(monkeypatch):
    monkey_setup(
        monkeypatch,
        events=[make_event(start="2026-12-18T00:00:00.0000000", is_all_day=True)],
    )
    assert tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    ) == ["Meeting (All day, started on Friday, 18/12/2026)"]


def test_missing_start(monkeypatch):
    monkey_setup(
        monkeypatch,
        events=[make_event()],
    )
    assert tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    ) == ["Meeting at Unknown Time"]


def test_fallback_with_keyerror(monkeypatch, capsys):
    monkey_setup(monkeypatch, status_code=502, body={})
    result = tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    )
    out = capsys.readouterr().out
    assert result is None
    assert "Code: unknown" in out
    assert "Status 502, Graph API Error: {} (Code: unknown)" in out


def test_fallback_with_typeerror(monkeypatch, capsys):
    monkey_setup(monkeypatch, status_code=502, body={"error": "some value"})
    result = tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    )
    out = capsys.readouterr().out
    assert result is None
    assert "Code: unknown" in out
    assert "Status 502, Graph API Error: {'error': 'some value'} (Code: unknown)" in out


def test_start_is_none(monkeypatch):
    event = make_event()
    event["start"] = None
    monkey_setup(monkeypatch, events=[event])
    assert tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    ) == ["Meeting at Unknown Time"]


def test_one_event_bad_datetime(monkeypatch):
    events = []
    events.append(make_event(subject="Game", start="2026-12-20T10:00:00.0000000"))
    events.append(make_event(start=1200))
    monkey_setup(monkeypatch, events=events)
    result = tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    )
    assert result == ["Game at 10:00 Sunday", "Meeting at Unknown Time"]


def test_page_link_follow(monkeypatch):
    calls = []
    responses = []
    responses.append(
        FakeResponse(
            200,
            {
                "value": [make_event(start="2026-12-20T10:00:00.0000000")],
                "@odata.nextLink": "fake link",
            },
        )
    )
    responses.append(
        FakeResponse(
            200,
            {
                "value": [
                    make_event(subject="Game", start="2026-12-20T10:00:00.0000000")
                ]
            },
        )
    )
    monkey_setup(monkeypatch)

    def fake_get(url, **kwargs):
        calls.append((url, kwargs["params"]))
        return responses.pop(0)

    monkeypatch.setattr(tools_graph.requests, "get", fake_get)

    result = tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    )

    assert result == ["Meeting at 10:00 Sunday", "Game at 10:00 Sunday"]
    assert len(calls) == 2
    assert calls[1] == ("fake link", None)


def test_failed_sign_in_token(monkeypatch, capsys):
    calls = []

    def fake_get(url, **kwargs):
        response = FakeResponse(200, {"somejson": "somejsonval"})
        calls.append(url)
        return response

    monkeypatch.setattr(tools_graph.requests, "get", fake_get)

    def fake_token_fail():
        raise RuntimeError("poor token")

    monkeypatch.setattr(tools_graph, "get_token", fake_token_fail)

    result = tools_graph.fetch_outlook_events(
        "2026-12-20T00:00:00+08:00", "2026-12-21T00:00:00+08:00"
    )
    out = capsys.readouterr().out

    assert out == "Error: Could not sign in to Microsoft: poor token\n"
    assert result is None
    assert calls == []
