from datetime import datetime
from datetime import timedelta
from config import TIMEZONE


def message_build():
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
        "You can add events to the calendar using the 'add_event' tool and check if there are any events and deadlines on a given day using the 'get_events' tool."
    )
    lines.append("The current date and time is " + today + " (Singapore time, UTC+8).")
    lines.append("Upcoming dates:")
    lines.extend(days)  # adds EACH day as its own line
    lines.append(
        "For relative date instructions such as today or next Monday, make use of current date and the list of days."
    )
    lines.append(
        "The current date and time above is always correct; times mentioned earlier in this conversation are out of date."
    )
    lines.append(
        "If the title, date, start time or end time is missing, ask the user, never invent these details."
    )
    lines.append("On replies, state the exact day and date.")

    content = "\n".join(lines)
    prompt = {"role": "system", "content": content}
    return prompt
