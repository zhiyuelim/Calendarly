from tools_graph import add_event


def test_missing_title():
    result = add_event("", "11/11/2026", all_day=True)
    assert result.startswith("Error: no title")


def test_all_day_type():
    result = add_event("Meeting", "11/11/2026", all_day="true")
    assert result.startswith("Error: all_day is")


def test_missing_times():
    result = add_event("Meeting", "11/11/2026")
    assert result.startswith("Error: start and end times")


def test_bad_date_format_timed():
    result = add_event("Meeting", "11/11/2026", "011:30", "12.30pm")
    assert result.startswith("Error: Erroneous date")


def test_bad_date_format_allday():
    result = add_event("Meeting", "2026-12-20", all_day=True)
    assert result.startswith("Error: Erroneous date")


def test_end_before_start():
    result = add_event("Meeting", "11/11/2030", "11:00", "10:00")
    assert result.startswith("Error: End time cannot be earlier")


def test_end_before_start_allday():
    result = add_event("Meeting", "11/11/2030", end_date="10/11/2030", all_day=True)
    assert result.startswith("Error: end_date cannot be before")
