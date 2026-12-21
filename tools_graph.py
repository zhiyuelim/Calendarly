from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote

import requests

from auth import AUTH_EXCEPTIONS, get_token
from config import DEADLINES_SUBSCRIPTION_ID, SG_OFFSET, SGT, TIMEZONE


def ask_yes_no(text: str) -> bool:  # y/n prompt for user
    while True:  # Loop while no y/n is given
        answer = input(f"Proceed {text}? (y/n): ").strip().lower()
        if answer in ["y", "n"]:
            return answer == "y"

        print(
            "Invalid input. Please enter 'y' or 'n'."
        )  # Let user know what is a valid input


def fetch_outlook_events(
    start_date: str, end_date: str, skip_free: bool = False, cal_id: str | None = None
) -> list[str] | None:
    try:  # shield against sign in failure
        token = get_token()
    except AUTH_EXCEPTIONS as e:
        print(f"Error: Could not sign in to Microsoft: {e}")
        return None

    headers = {
        "Authorization": f"Bearer {token}",
        "Prefer": f'outlook.timezone="{SGT}"',
    }
    next_url = (
        "https://graph.microsoft.com/v1.0/me/calendarView"
        if not cal_id
        else f"https://graph.microsoft.com/v1.0/me/calendars/{quote(cal_id, safe='')}/calendarView"
    )  # no cal_id means a search on main calendar
    query: dict[str, Any] | None = {
        "startDateTime": start_date,
        "endDateTime": end_date,
        "$top": 100,
    }
    events = []
    label = (
        "deadlines" if cal_id else "events"
    )  # shows up in error messages to direct users to which calendar failed
    while next_url:  # Loop while there are still events
        try:  # Shield against Connection and Timeout Errors
            response = requests.get(
                next_url, params=query, headers=headers, timeout=(5, 120)
            )
        except requests.exceptions.RequestException:
            print(
                f"Error connecting to Microsoft Graph API at {next_url} while fetching {label}. Please check your network connection."
            )
            return None

        if (
            response.status_code != 200
        ):  # 200 is the expected status_code on a successful read
            try:  # Shield against non-json body, missing key, wrong types
                error = response.json()["error"]
                error_message = error["message"]
                error_code = error["code"]
            except (ValueError, KeyError, TypeError):
                error_message = response.text
                error_code = "unknown"
            print(
                f"Status {response.status_code}, Graph API Error: {error_message} (Code: {error_code}). Unable to confirm {label} from {start_date} to {end_date}."
            )  # Let user know what was the error
            return None

        try:  # Shield against non-json body, data not being a dict and value being null or not a list
            data = response.json()
            events.extend(data.get("value"))
        except (ValueError, AttributeError, TypeError):
            print(
                f"Error: Unexpected response format from Microsoft Graph API while fetching {label}. Following is the raw response text: {response.text[:200]}"
            )
            return None

        next_url = data.get("@odata.nextLink")
        query = None  # Clear query for subsequent pages

    found = []
    for event in events:  # Loop through all the events found
        try:  # if event or start are not dicts
            start = event.get("start") or {}
            start_time = start.get("dateTime")
            all_day = event.get("isAllDay", False)
            cancelled = event.get("isCancelled", False)
            status = event.get("showAs", None)
        except AttributeError as e:
            print(f"Error: Erroneous format response from Microsoft: {e}")
            continue
        fallback = "(All day)" if all_day else "at Unknown Time"
        try:  # shield against ValueError from parsing
            if isinstance(
                start_time, str
            ):  # proceeds with slicing and comparison only when start_time is str
                day_date = datetime.strptime(start_time[0:10], "%Y-%m-%d")
                time_str = "at " + start_time[11:16]
                if (
                    start_time[0:10] < start_date[0:10]
                ):  # event started before queried date
                    day_str = day_date.strftime("%A, %d/%m/%Y")
                    time_str = (
                        f"(All day, started on {day_str})"
                        if all_day
                        else time_str + f" on {day_str} (still ongoing)"
                    )  # different strings for all-day and non all-day events
                else:  # non multi-day events
                    day_str = day_date.strftime("%A")
                    time_str = "(All day)" if all_day else time_str + " " + day_str
            else:  # not a string: no time to parse, use the fallback
                time_str = fallback
        except ValueError:
            time_str = fallback

        found_event = (
            event.get("subject") or "(No Title Found)"
        )  # If no subject / title in event found

        if (
            cancelled or (skip_free and status == "free")
        ):  # prevent free from producing clash in add_event and cancelled events are skipped for all callers
            continue  # skip the appending to found

        found.append(f"{found_event} {time_str}")  # appends all events found in range
    return found


def add_event(
    title: str,
    event_date: str,
    start: str | None = None,
    end: str | None = None,
    venue: str | None = None,
    end_date: str | None = None,
    all_day: bool = False,
) -> str:
    if (
        not isinstance(title, str) or not title.strip()
    ):  # Missing title or title is not a string
        return "Error: no title provided. Ask user for a title for the event."
    if not isinstance(all_day, bool):
        return "Error: all_day is the wrong type. It should be a boolean"
    if not all_day and (not start or not end):
        return "Error: start and end times not provided. Ask user for both."
    now = datetime.now(TIMEZONE).replace(
        tzinfo=None
    )  # .replace to remove timezone label for comparison with naive start_dt
    if not all_day:
        try:  # format parameters to datetime format
            start_dt = datetime.strptime(f"{event_date} {start}", "%d/%m/%Y %H:%M")
            end_dt = (
                datetime.strptime(f"{end_date} {end}", "%d/%m/%Y %H:%M")
                if end_date
                else datetime.strptime(f"{event_date} {end}", "%d/%m/%Y %H:%M")
            )
        except ValueError:  # shield against bad formatting
            return "Error: Erroneous date format, format to DD/MM/YYYY HH:MM"

        if (
            end_dt <= start_dt
        ):  # if end is earlier which could mean either end crosses midnight or an erroneous end or start was provided by the user
            return "Error: End time cannot be earlier than or same as start time. Use end_date only if it is later than event_date else ask user for the correct time."

        # two variables for the formatted display of day, date and time for start and end
        display_start = start_dt.strftime("%A, %d/%m/%Y %H:%M")
        display_end = end_dt.strftime("%A, %d/%m/%Y %H:%M")

        if start_dt < now:  # if start provided was in the past
            print(f"{display_start} is in the past.")
            if not ask_yes_no(
                "with past date"
            ):  # prompt user if they want to proceed adding to a past date
                return f"Cancelled: {display_start} has already passed the current Singapore time, {now.strftime('%A, %d/%m/%Y %H:%M')}. User chose to abort action, ask user if they meant a different date or time."
    else:
        try:  # format parameters to datetime format
            start_dt = datetime.strptime(f"{event_date}", "%d/%m/%Y")
            end_dt = (
                datetime.strptime(f"{end_date}", "%d/%m/%Y")
                if end_date
                else datetime.strptime(f"{event_date}", "%d/%m/%Y")
            )
        except ValueError:  # shield against bad formatting
            return "Error: Erroneous date format, format to DD/MM/YYYY"
        last_day = end_dt  # last day of an all day event
        end_dt += timedelta(days=1)  # addition as graphs end date is exclusive
        if end_dt <= start_dt:  # if end_date is before event_date
            return "Error: end_date cannot be before event_date. Use end_date only if it is later than event_date else ask user for the correct date."

        # two variables for the formatted display of day, date and time for start and end
        display_start = start_dt.strftime("%A, %d/%m/%Y")
        display_end = last_day.strftime("%A, %d/%m/%Y")
        if start_dt.date() < now.date():  # if start provided was in the past
            print(f"{display_start} is in the past.")
            if not ask_yes_no(
                "with past date"
            ):  # prompt user if they want to proceed adding to a past date
                return f"Cancelled: {display_start} is before today's date, {now.strftime('%A, %d/%m/%Y')}. User chose to abort action, ask user if they meant a different date."
    # ISO strings for Microsoft Graph API
    start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%S")
    end_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%S")

    check = fetch_outlook_events(
        start_iso + SG_OFFSET, end_iso + SG_OFFSET, skip_free=True
    )  # Check for clashed events, skip_free to avoid clash with "free" events

    if check is None:  # None is only returned from fetch function when errors arise
        print(
            "Error fetching events. Proceeding to add the event without conflict check."
        )
    elif len(check) == 0:  # No events found clashing
        print("No clashed events found.")
    else:  # There are clashes
        print(f"Event '{title}' conflicts with {', '.join(check)}.")

        if not ask_yes_no(
            "despite conflict"
        ):  # Check with user if they want to proceed despite the clash
            return f"User has cancelled the event creation due to clash with {', '.join(check)}."

        print("Proceeding to add the event despite the conflict.")

    # Build the event as a dictionary
    event_data: dict[str, Any] = {
        "subject": title,
        "start": {"dateTime": start_iso, "timeZone": SGT},
        "end": {"dateTime": end_iso, "timeZone": SGT},
        "isAllDay": all_day,
    }

    # Double check before actual write for extra protection against wrong details / possible made-up details if model goes off track
    if event_data["isAllDay"]:
        event_data["showAs"] = "free"
        if display_start == display_end:
            print(
                f"Adding the following event, please check:\nTitle: {event_data['subject']}\nTime: All day event on {display_start}"
            )
        else:
            print(
                f"Adding the following all day event, please check:\nTitle: {event_data['subject']}\nStart: {display_start}\nEnd: {display_end}"
            )
    else:
        print(
            f"Adding the following event, please check:\nTitle: {event_data['subject']}\nStart Time: {display_start}\nEnd Time: {display_end}"
        )
    if venue:  # if venue is provided
        event_data["location"] = {"displayName": venue}
        print(f"Venue: {venue}")

    print()  # new line before prompt

    if not ask_yes_no(
        "with addition of the above event"
    ):  # Allows user to double confirm and cancel if wrong details are fed
        return "User has declined to add event. Event creation has been cancelled."

    # Send the event to Microsoft Graph
    try:  # Shield against sign-in failure to microsoft
        token = get_token()
    except AUTH_EXCEPTIONS as e:
        return f"Error: Could not sign in to Microsoft: {e}"

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:  # Shield against connection and timeout errors
        response = requests.post(
            "https://graph.microsoft.com/v1.0/me/events",
            json=event_data,
            headers=headers,
            timeout=(5, 120),
        )
    except requests.exceptions.RequestException:
        return "Error connecting to Microsoft Graph API. Please check your network connection."

    if response.status_code == 201:  # 201 code indicates a successful write
        if event_data["isAllDay"]:
            if display_start == display_end:
                return (
                    f"All day event '{title}' created successfully on {display_start}."
                )
            else:
                return f"All day event '{title}' created successfully from {display_start} to {display_end}."
        return f"Event '{title}' created successfully from {display_start} to {display_end}."
    else:  # if failed to add
        try:  # get error_message while shielding against errors
            error_message = (
                response.json().get("error", {}).get("message", "Unknown error")
            )
        except (ValueError, KeyError, AttributeError):
            error_message = response.text
        return f"Error creating event: {error_message}."  # feed agent the issue


def get_events(query_date: str) -> str:
    try:  # format date while shielding against ValueError
        target = datetime.strptime(query_date, "%d/%m/%Y").date()
    except ValueError:
        return "Error: Erroneous date format, format to DD/MM/YYYY"
    weekday_date = target.strftime(
        "%A, %d/%m/%Y"
    )  # weekday + date for replies so model can directly get both rather than figuring it out itself
    next_day = target + timedelta(days=1)  # get next day date
    start_date = target.strftime("%Y-%m-%dT00:00:00" + SG_OFFSET)
    end_date = next_day.strftime(
        "%Y-%m-%dT00:00:00" + SG_OFFSET
    )  # midnight of query_date to midnight of the next day
    found = fetch_outlook_events(start_date, end_date)

    parts = []  # parts list for deadlines and events lists to be appended

    if found:  # if there are events found
        parts.append(f"Events on {weekday_date}: " + ", ".join(found))
    elif found is None:  # if the request failed
        parts.append("Unable to check main calendar for events.")
    else:  # nothing found
        parts.append(f"No events found on {weekday_date}.")

    if DEADLINES_SUBSCRIPTION_ID:  # if there was an id provided in .env
        deadlines = fetch_outlook_events(
            start_date, end_date, cal_id=DEADLINES_SUBSCRIPTION_ID
        )
        if deadlines:  # if deadlines were found
            parts.append(f"Deadlines on {weekday_date}: " + ", ".join(deadlines))
        elif deadlines is None:  # if the search failed
            parts.append("Unable to check deadline calendar.")
        else:  # nothing found
            parts.append(f"No deadlines found on {weekday_date}.")

    message = "\n".join(parts)
    return message


tools = [
    {
        "type": "function",
        "function": {
            "name": "add_event",
            "description": "Add an event to an Outlook calendar. Only call this tool once user has provided title and event_date. If event is not an all day event, start and end are required as well. If not provided, ask from user, never guess.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "The title of the event.",
                    },
                    "event_date": {
                        "type": "string",
                        "description": "The date of the event in DD/MM/YYYY format.",
                    },
                    "start": {
                        "type": "string",
                        "description": "The start time of the event in 24-hour format (HH:MM). Required unless all_day is true.",
                    },
                    "end": {
                        "type": "string",
                        "description": "The end time of the event in 24-hour format (HH:MM). Required unless all_day is true.",
                    },
                    "venue": {
                        "type": "string",
                        "description": "The venue of the event (optional).",
                    },
                    "end_date": {
                        "type": "string",
                        "description": "The end date of the event in DD/MM/YYYY format (optional). Include it only when the event ends on a later day than event_date. If all_day is true, pass the last day of the event inclusive.",
                    },
                    "all_day": {
                        "type": "boolean",
                        "description": "Only set to true if user explicitly states that event to be added is all day. If true, start and end should be left out.",
                    },
                },
                "required": ["title", "event_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_events",
            "description": "Get events and deadlines for a specific date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query_date": {
                        "type": "string",
                        "description": "The date to check, in DD/MM/YYYY format.",
                    }
                },
                "required": ["query_date"],
            },
        },
    },
]


def run_tool(name: str, args: Any) -> str:  # runs the tools
    if not isinstance(args, dict):  # arguments in the wrong format
        return "Error: Arguments must be an object."
    try:  # shield against poor tool calls, missing arguments or any error in tool calls
        if name == "add_event":
            return add_event(**args)
        elif name == "get_events":
            return get_events(**args)
        else:
            return f"Tool '{name}' not found."
    # catch-all so any uncaught crashes are returned as an error to the model rather than ending the session
    except Exception as e:  # noqa: BLE001
        return f"Error running tool '{name}': {e}"
