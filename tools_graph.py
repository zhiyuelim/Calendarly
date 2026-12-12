import requests
from auth import get_token
from datetime import datetime
from datetime import timedelta

SG_OFFSET = "+08:00" # Access for all functions
SGT = "Singapore Standard Time"

def ask_yes_no(text):
    while True:
        answer = input(f"Proceed {text}? (y/n): ").strip().lower()
        if answer in ["y", "n"]:
            return True if answer == "y" else False

        print("Invalid input. Please enter 'y' or 'n'.")

def fetch_outlook_events(start_date, end_date, skip_free = False):
    try:
        token = get_token()
    except Exception as e:
        print(f"Error: Could not sign in to Microsoft: {e}")
        return None

    headers = {"Authorization": f"Bearer {token}", "Prefer": f'outlook.timezone="{SGT}"'}
    next_url = "https://graph.microsoft.com/v1.0/me/calendarView"
    query = {"startDateTime": start_date, "endDateTime": end_date, "$top": 100}
    events = []
    while next_url:
        try:
            response = requests.get(next_url, params=query, headers=headers, timeout = (5, 120))
        except requests.exceptions.RequestException:
            print(f"Error connecting to Microsoft Graph API at {next_url}. Please check your network connection.")
            return None

        if response.status_code != 200:
            try:
                error = response.json()["error"]
                error_message = error["message"]
                error_code = error["code"]
            except (ValueError, KeyError, TypeError):
                error_message = response.text
                error_code = "unknown"
            print(f"Status {response.status_code}, Graph API Error: {error_message} (Code: {error_code}). Unable to confirm events from {start_date} to {end_date}.")
            return None
        
        try: 
            data = response.json()
            events.extend(data.get("value"))
        except (ValueError, AttributeError, TypeError):
            print(f"Error: Unexpected response format from Microsoft Graph API. Following is the raw response text: {response.text[:200]}")
            return None
        
        next_url = data.get("@odata.nextLink")
        query = None  # Clear query for subsequent pages
    
    found = []  
    for event in events:
        try:
            start = event.get("start",{})
            start_time = start.get("dateTime",None)
            all_day = event.get("isAllDay", False)
            cancelled = event.get("isCancelled", False)
            status = event.get("showAs", None)
        except AttributeError as e:
            print(f"Error: Erroneous format response from Microsoft: {e}")
            continue
            
        if all_day:
            time_str = "All day"
        else:
            time_str = start_time[11:16] if isinstance(start_time, str) else "Unknown Time" # Extract HH:MM from the datetime string
        found_event = event.get("subject") or "(No Title Found)"
        if cancelled or (skip_free and status == "free"):
            continue
        
        found.append(f"{found_event} at {time_str}")
    return found

def add_event(title, event_date, start, end, venue=None, end_date=None):
    if not isinstance(title, str) or not title.strip():
        return "Error: no title provided. Ask user for a title for the event."
    # 1. Turn the text into real datetimes
    try:
        start_dt = datetime.strptime(f"{event_date} {start}", "%d/%m/%Y %H:%M")
        end_dt = datetime.strptime(f"{end_date} {end}", "%d/%m/%Y %H:%M") if end_date else datetime.strptime(f"{event_date} {end}", "%d/%m/%Y %H:%M") 
    except ValueError:
        return "Error: Erroneous date format, format to DD/MM/YYYY HH:MM"
    
    if end_dt <= start_dt:
        return "Error: End time cannot be earlier than or same as start time. Use end_date only if it is later than event_date else ask user for the correct time."
    
    if start_dt < datetime.now():
        print(f"{start_dt.strftime('%d/%m/%Y %H:%M')} is in the past.")
        if not ask_yes_no("with past date"):
            return "Error: The start date is in the past. User chose to abort action, ask user for the correct date."

    # ISO strings for Microsoft Graph API
    start_iso = start_dt.strftime("%Y-%m-%dT%H:%M:%S")
    end_iso = end_dt.strftime("%Y-%m-%dT%H:%M:%S")
    # 2. Check for clashed events
    check = fetch_outlook_events(start_iso + SG_OFFSET, end_iso + SG_OFFSET, skip_free = True)

    if check is None:
        print("Error fetching events. Proceeding to add the event without conflict check.")
    elif len(check) == 0:
        print("No clashed events found.")
    else:
        print(f"Event '{title}' conflicts with {', '.join(check)}.")

        if not ask_yes_no("despite conflict"):
            return f"User has cancelled the event creation due to clash with {', '.join(check)}."

        print("Proceeding to add the event despite the conflict.")



    # 3. Build the event as a dictionary
    event_data = {
        "subject": title,
        "start": {
            "dateTime": start_iso,
            "timeZone": SGT
        },
        "end": {
            "dateTime": end_iso,
            "timeZone": SGT
        }
    }
    
    # 4. Double check before actual write
    print(f"Adding the following event, please check:\nTitle: {event_data['subject']}\nStart Time: {start_dt.strftime('%d/%m/%Y %H:%M')}\nEnd Time: {end_dt.strftime('%d/%m/%Y %H:%M')}")
    if venue:
        event_data["location"] = {"displayName": venue}
        print(f"Venue: {venue}")
    print()

    if not ask_yes_no("with addition of the above event"):
        return "User has declined to add event. Event creation has been cancelled."

    # 5. Send the event to Microsoft Graph
    try:
        token = get_token()
    except Exception as e:
        return f"Error: Could not sign in to Microsoft: {e}"
        
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    try:
        response = requests.post("https://graph.microsoft.com/v1.0/me/events", json=event_data, headers=headers, timeout = (5, 120))
    except requests.exceptions.RequestException:
        return "Error connecting to Microsoft Graph API. Please check your network connection."
    
    if response.status_code == 201:
        return f"Event '{title}' created successfully from {start_dt.strftime('%d/%m/%Y %H:%M')} to {end_dt.strftime('%d/%m/%Y %H:%M')}."
    else:
        try:
            error_message = response.json().get("error", {}).get("message", "Unknown error")
        except (ValueError, KeyError, AttributeError):
            error_message = response.text
        return f"Error creating event: {error_message}."


def get_events(query_date):
    try:
        target = datetime.strptime(query_date, "%d/%m/%Y").date()
    except ValueError:
        return "Error: Erroneous date format, format to DD/MM/YYYY"
    next_day = target + timedelta(days = 1)
    start_date = target.strftime("%Y-%m-%dT00:00:00"+SG_OFFSET)
    end_date = next_day.strftime("%Y-%m-%dT00:00:00"+SG_OFFSET)
    found = fetch_outlook_events(start_date, end_date)
    if found is None:
        return "Error: could not fetch events from Outlook. Tell the user the calendar couldn't be checked."  # Error message returned to Agent
    elif len(found) == 0:
        return f"No events found on {query_date}."
    else:
        return f"Events on {query_date}: " + ", ".join(found)
    


tools = [
    {
        "type": "function",
        "function": { 
            "name": "add_event",
            "description": "Add an event to an Outlook calendar. Only call this tool once user has provided title, start, end and event_date. If not provided, ask from user, never guess.",
            "parameters": {
                "type": "object",
                "properties": {
                   "title": {"type": "string", "description": "The title of the event."},
                   "event_date": {"type": "string", "description": "The date of the event in DD/MM/YYYY format."},
                   "start": {"type": "string", "description": "The start time of the event in 24-hour format (HH:MM)."},
                   "end": {"type": "string", "description": "The end time of the event in 24-hour format (HH:MM)."},
                   "venue": {"type": "string", "description": "The venue of the event (optional)."},
                   "end_date" : {"type": "string", "description": "The end date of the event in DD/MM/YYYY format (optional). Include it only when the event ends on a later day than event_date"}
                },
                "required": ["title", "event_date", "start", "end"]
            }
        }
    },
    
   
    {
        "type": "function",
        "function": {
            "name": "get_events",
            "description": "Get events for a specific date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query_date": {"type": "string", "description": "The date to check, in DD/MM/YYYY format."}
                },
                "required": ["query_date"]
            }
        }
    }
    
]

def run_tool(name, args):
    if not isinstance(args, dict):
        return "Error: Arguments must be an object."
    try:
        if name == "add_event":
            return add_event(**args)
        elif name == "get_events":
            return get_events(**args)
        else:
            return f"Tool '{name}' not found."
    except Exception as e:
        return f"Error running tool '{name}': {str(e)}"