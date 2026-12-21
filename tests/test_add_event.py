import requests

import tools_graph


def test_missing_title():
    result = tools_graph.add_event("", "11/11/2026", all_day=True)
    assert result.startswith("Error: no title")


def test_all_day_type():
    result = tools_graph.add_event("Meeting", "11/11/2026", all_day="true")
    assert result.startswith("Error: all_day is")


def test_missing_times():
    result = tools_graph.add_event("Meeting", "11/11/2026")
    assert result.startswith("Error: start and end times")


def test_bad_date_format_timed():
    result = tools_graph.add_event("Meeting", "11/11/2026", "011:30", "12.30pm")
    assert result.startswith("Error: Erroneous date")


def test_bad_date_format_allday():
    result = tools_graph.add_event("Meeting", "2026-12-20", all_day=True)
    assert result.startswith("Error: Erroneous date")


def test_end_before_start():
    result = tools_graph.add_event("Meeting", "11/11/2030", "11:00", "10:00")
    assert result.startswith("Error: End time cannot be earlier")


def test_end_before_start_allday():
    result = tools_graph.add_event(
        "Meeting", "11/11/2030", end_date="10/11/2030", all_day=True
    )
    assert result.startswith("Error: end_date cannot be before")


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data
        self.text = str(data)

    def json(self):
        if isinstance(self._data, str):
            raise ValueError("Fake non-JSON body")
        return self._data


def fake_add(monkeypatch, answers, clash, post):
    sent = []

    def fake_ask_yes_no(prompt):
        return answers[prompt]

    def fake_fetch(start, end, skip_free=False):
        return clash

    def fake_post(*args, **kwargs):
        sent.append(kwargs["json"])
        if isinstance(post, Exception):
            raise post
        return post

    monkeypatch.setattr(tools_graph, "ask_yes_no", fake_ask_yes_no)
    monkeypatch.setattr(tools_graph, "fetch_outlook_events", fake_fetch)
    monkeypatch.setattr(tools_graph, "get_token", lambda: "fake_token")
    monkeypatch.setattr(tools_graph.requests, "post", fake_post)

    return sent


def test_final_confirm_declined(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": False},
        [],
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")

    assert (
        result == "User has declined to add event. Event creation has been cancelled."
    )
    assert sent == []


def test_past_date_declined(monkeypatch):
    sent = fake_add(monkeypatch, {"with past date": False}, [], FakeResponse(201, {}))
    result = tools_graph.add_event("Meeting", "16/12/2026", "10:00", "11:00")

    assert result.startswith(
        "Cancelled: Wednesday, 16/12/2026 10:00 has already passed the current Singapore time"
    )
    assert sent == []


def test_all_day_past_date_declined(monkeypatch):
    sent = fake_add(monkeypatch, {"with past date": False}, [], FakeResponse(201, {}))
    result = tools_graph.add_event("Meeting", "16/12/2026", all_day=True)

    assert result.startswith("Cancelled: Wednesday, 16/12/2026 is before today's date")
    assert sent == []


def test_clash_declined(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"despite conflict": False},
        ["Meeting", "Game"],
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")

    assert (
        result
        == "User has cancelled the event creation due to clash with Meeting, Game."
    )
    assert sent == []


def test_timed_events_confirmed(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")

    assert (
        result
        == "Event 'Meeting' created successfully from Monday, 16/12/2030 10:00 to Monday, 16/12/2030 11:00."
    )
    assert len(sent) == 1
    assert sent[0] == {
        "subject": "Meeting",
        "start": {
            "dateTime": "2030-12-16T10:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "end": {
            "dateTime": "2030-12-16T11:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "isAllDay": False,
    }


def test_all_day_confirmed_single(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", all_day=True)

    assert (
        result == "All day event 'Meeting' created successfully on Monday, 16/12/2030."
    )
    assert len(sent) == 1
    assert sent[0] == {
        "subject": "Meeting",
        "start": {
            "dateTime": "2030-12-16T00:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "end": {
            "dateTime": "2030-12-17T00:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "isAllDay": True,
        "showAs": "free",
    }


def test_all_day_confirmed_multi(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event(
        "Meeting", "16/12/2030", end_date="18/12/2030", all_day=True
    )

    assert (
        result
        == "All day event 'Meeting' created successfully from Monday, 16/12/2030 to Wednesday, 18/12/2030."
    )
    assert len(sent) == 1
    assert sent[0] == {
        "subject": "Meeting",
        "start": {
            "dateTime": "2030-12-16T00:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "end": {
            "dateTime": "2030-12-19T00:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "isAllDay": True,
        "showAs": "free",
    }


def test_connection_error(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        requests.exceptions.ConnectionError("some connection error"),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")

    assert (
        result
        == "Error connecting to Microsoft Graph API. Please check your network connection."
    )
    assert len(sent) == 1


def test_graph_rejects(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        FakeResponse(401, {"error": {"message": "some message"}}),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")

    assert result == ("Error creating event: some message.")
    assert len(sent) == 1


def test_sign_in_fail(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        FakeResponse(201, {}),
    )

    def raise_exception():
        raise RuntimeError("fake sign-in failure")

    monkeypatch.setattr(tools_graph, "get_token", raise_exception)
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")

    assert result == "Error: Could not sign in to Microsoft: fake sign-in failure"
    assert sent == []


def test_past_date_confirmed(monkeypatch):
    sent = fake_add(
        monkeypatch,
        {"with past date": True, "with addition of the above event": True},
        [],
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event("Meeting", "16/12/2026", "10:00", "11:00")
    assert (
        result
        == "Event 'Meeting' created successfully from Wednesday, 16/12/2026 10:00 to Wednesday, 16/12/2026 11:00."
    )
    assert len(sent) == 1
    assert sent[0] == {
        "subject": "Meeting",
        "start": {
            "dateTime": "2026-12-16T10:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "end": {
            "dateTime": "2026-12-16T11:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "isAllDay": False,
    }


def test_clash_check_fail(monkeypatch, capsys):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        None,
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")
    assert (
        result
        == "Event 'Meeting' created successfully from Monday, 16/12/2030 10:00 to Monday, 16/12/2030 11:00."
    )
    assert len(sent) == 1
    assert sent[0] == {
        "subject": "Meeting",
        "start": {
            "dateTime": "2030-12-16T10:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "end": {
            "dateTime": "2030-12-16T11:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "isAllDay": False,
    }
    out = capsys.readouterr().out
    assert "No clashed events found." not in out
    assert "without conflict check" in out


def test_venue_given(monkeypatch, capsys):
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        FakeResponse(201, {}),
    )
    result = tools_graph.add_event(
        "Meeting", "16/12/2030", "10:00", "11:00", venue="Room 101"
    )
    assert (
        result
        == "Event 'Meeting' created successfully from Monday, 16/12/2030 10:00 to Monday, 16/12/2030 11:00."
    )
    assert len(sent) == 1
    assert sent[0] == {
        "subject": "Meeting",
        "start": {
            "dateTime": "2030-12-16T10:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "end": {
            "dateTime": "2030-12-16T11:00:00",
            "timeZone": "Singapore Standard Time",
        },
        "isAllDay": False,
        "location": {"displayName": "Room 101"},
    }
    out = capsys.readouterr().out
    assert "Venue: Room 101" in out


def test_graph_rejects_non_json(monkeypatch):
    html_body = "<html><head><title>502 Bad Gateway</title></head><body><h1>502 Bad Gateway</h1></body></html>"
    sent = fake_add(
        monkeypatch,
        {"with addition of the above event": True},
        [],
        FakeResponse(502, html_body),
    )
    result = tools_graph.add_event("Meeting", "16/12/2030", "10:00", "11:00")

    assert result == f"Error creating event: {html_body}."
    assert len(sent) == 1
