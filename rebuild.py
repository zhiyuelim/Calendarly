from datetime import datetime, timedelta

from config import TIMEZONE


def message_build() -> dict[str, str]:
    now = datetime.now(TIMEZONE)  # Singapore Time regardless of machine
    today = now.strftime("%A, %d/%m/%Y, %H:%M:%S")  # day, date and time now
    days = []  # list of all the following 7 days
    for days_from_today in range(1, 8):
        day = now + timedelta(days=days_from_today)
        if days_from_today == 1:
            days.append(
                "Tomorrow: " + day.strftime("%A, %d/%m/%Y")
            )  # get day and date with tomorrow label for model to directly map the word
        else:
            days.append(day.strftime("%A, %d/%m/%Y"))  # get day and date

    lines = []  # list of lines for easy editing of system prompt down the line
    lines.append("You are a helpful assistant that can manage an Outlook calendar.")
    lines.append(
        "You can add all-day and timed events to the calendar using the 'add_event' tool and check if there are any events and deadlines on a given day using the 'get_events' tool."
    )
    lines.append(
        "Always make use of get_events to answer calendar questions instead of reusing earlier answers."
    )
    lines.append("The current date and time is " + today + " (Singapore time, UTC+8).")
    lines.append("Upcoming dates:")
    lines.extend(days)  # adds EACH day as its own line
    lines.append(
        "If user mentions 'next <weekday>', ask the user what the specific date is and do not run any tools until the user has confirmed the date."
    )
    lines.append(
        "For relative date instructions such as today or tomorrow, make use of current date and the list of days."
    )
    lines.append(
        "The current date and time above is always correct; times mentioned earlier in this conversation are out of date."
    )
    lines.append(
        "If the title or date is missing, ask the user. Unless the event is all-day, also ask for the start and end time if they are missing. Never invent any details."
    )
    lines.append(
        "Optional details such as venue should only be included if provided by the user, never reuse details from a different event."
    )
    lines.append("On replies, state the exact day and date.")
    lines.append(
        "If the user has declined confirmation, acknowledge the cancellation without asking for a second confirmation."
    )

    content = "\n".join(lines)
    prompt = {"role": "system", "content": content}
    return prompt
