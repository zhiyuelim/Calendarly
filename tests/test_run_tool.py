import pytest

import tools_graph


def test_non_dict_args():
    result = tools_graph.run_tool("add_event", "non-dict arg")
    assert result == "Error: Arguments must be an object."


def test_unknown_tool():
    result = tools_graph.run_tool("unknown tool", {"some_key": "some value"})
    assert result == "Tool 'unknown tool' not found."


def test_calls_to_get_events(monkeypatch):
    calls = []

    def fake_get_events(**kwargs):
        calls.append(kwargs)
        return "fake events"

    monkeypatch.setattr(tools_graph, "get_events", fake_get_events)
    result = tools_graph.run_tool("get_events", {"query_date": "20/12/2026"})
    assert result == "fake events"
    assert calls == [{"query_date": "20/12/2026"}]


def test_run_tool_exception(monkeypatch):
    calls = []

    def fake_get_events(**kwargs):
        calls.append(kwargs)
        raise RuntimeError("fake exception")

    monkeypatch.setattr(tools_graph, "get_events", fake_get_events)
    result = tools_graph.run_tool("get_events", {"query_date": "20/12/2026"})
    assert result == "Error running tool 'get_events': fake exception"
    assert calls == [{"query_date": "20/12/2026"}]


def test_keyboard_interrupt(monkeypatch):
    calls = []

    def fake_get_events(**kwargs):
        calls.append(kwargs)
        raise KeyboardInterrupt

    monkeypatch.setattr(tools_graph, "get_events", fake_get_events)
    with pytest.raises(KeyboardInterrupt):
        tools_graph.run_tool("get_events", {"query_date": "20/12/2026"})

    assert calls == [{"query_date": "20/12/2026"}]
