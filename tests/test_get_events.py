import tools_graph


def fake_calendars(monkeypatch, main, deadlines, deadlines_id=""):
    calls = []

    def fake_fetch(start, end, cal_id=None):
        calls.append((start, end, cal_id))
        if cal_id:
            return deadlines
        return main

    monkeypatch.setattr(tools_graph, "fetch_outlook_events", fake_fetch)
    monkeypatch.setattr(tools_graph, "DEADLINES_SUBSCRIPTION_ID", deadlines_id)
    return calls


def test_bad_date():
    result = tools_graph.get_events("2026-11-15")
    assert result.startswith("Error: Erroneous date format")


def test_deadlines_fails(monkeypatch):
    fake_calendars(
        monkeypatch, main=["Meeting", "Game"], deadlines=None, deadlines_id="12121212"
    )
    result = tools_graph.get_events("20/12/2026")

    assert (
        result
        == "Events on Sunday, 20/12/2026: Meeting, Game\nUnable to check deadline calendar."
    )


def test_main_fails(monkeypatch):
    fake_calendars(
        monkeypatch, main=None, deadlines=["Meeting", "Game"], deadlines_id="12121212"
    )
    result = tools_graph.get_events("20/12/2026")

    assert (
        result
        == "Unable to check main calendar for events.\nDeadlines on Sunday, 20/12/2026: Meeting, Game"
    )


def test_both_empty(monkeypatch):
    fake_calendars(monkeypatch, main=[], deadlines=[], deadlines_id="12121212")
    result = tools_graph.get_events("20/12/2026")

    assert (
        result
        == "No events found on Sunday, 20/12/2026.\nNo deadlines found on Sunday, 20/12/2026."
    )


def test_no_id(monkeypatch):
    fake_calendars(monkeypatch, main=["Meeting", "Game"], deadlines=[])
    result = tools_graph.get_events("20/12/2026")

    assert result == "Events on Sunday, 20/12/2026: Meeting, Game"


def test_window_requested(monkeypatch):
    calls = fake_calendars(
        monkeypatch, main=[], deadlines=["Meeting", "Game"], deadlines_id="12121212"
    )
    tools_graph.get_events("31/12/2026")
    assert calls == [
        ("2026-12-31T00:00:00+08:00", "2027-01-01T00:00:00+08:00", None),
        ("2026-12-31T00:00:00+08:00", "2027-01-01T00:00:00+08:00", "12121212"),
    ]
