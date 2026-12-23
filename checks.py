import os
from datetime import datetime, timedelta

import requests

from auth import AUTH_EXCEPTIONS, get_token
from config import DEADLINES_SUBSCRIPTION_ID, MODEL, SG_OFFSET, TIMEZONE
from tools_graph import fetch_outlook_events


# checks if deadline id works
def check_deadlines() -> None:
    if not DEADLINES_SUBSCRIPTION_ID:
        return
    now = datetime.now(TIMEZONE).replace(tzinfo=None)
    tomorrow = now + timedelta(days=1)  # get next day date
    start = now.strftime("%Y-%m-%dT00:00:00" + SG_OFFSET)
    end = tomorrow.strftime("%Y-%m-%dT00:00:00" + SG_OFFSET)
    result = fetch_outlook_events(start, end, cal_id=DEADLINES_SUBSCRIPTION_ID)
    if result is None:
        print(
            "The deadlines calendar couldn't be read. Deadline lookups will likely fail until it's fixed. Please check DEADLINES_SUBSCRIPTION_ID in .env"
        )


def check_settings() -> bool:
    # Check if the GRAPH_CLIENT_ID environment variable is set and reject placeholder value
    if os.getenv("GRAPH_CLIENT_ID") == "your-client-id-here":
        print(
            "GRAPH_CLIENT_ID is set to the placeholder value. Please set it to your actual client ID."
        )
        return False

    if not os.getenv("GRAPH_CLIENT_ID"):
        print(
            "GRAPH_CLIENT_ID is not set. Please set it to your actual client ID."
        )  # points user to set up their ID
        return False

    return True


def check_ollama(url: str) -> bool:
    # Check if the Ollama API is reachable and if MODEL is installed
    tags_url = f"{url.replace('/api/chat', '/api/tags')}"
    try:  # shield against connection and timeout errors
        response = requests.get(tags_url, timeout=5)
    except requests.exceptions.RequestException:
        print(
            f"Error connecting to Ollama API at {tags_url}. Please check the provided URL and your network connection."
        )
        return False

    if response.status_code != 200:  # a successful read would produce status code 200
        try:  # shield against non-json body, missing key or a wrong data type
            error_message = response.json()["error"]
        except (ValueError, KeyError, TypeError):
            error_message = response.text

        print(
            f"Error: Ollama API returned with status code: {response.status_code}, with message: {error_message}."
        )
        return False

    try:  # shield against non-json body, missing key, response not being a dict and models being NULL or containing non-dict entries
        models_list = response.json().get("models", [])
        model_names = []
        for model in models_list:
            model_names.append(model["name"])

        if MODEL not in model_names:  # MODEL is not installed
            print(
                f"Error: Model {MODEL} not found in Ollama API. Please check the model name and that it has been installed. Following are the installed models: {', '.join(model_names) or 'none'}"
            )
            return False
    except (ValueError, KeyError, AttributeError, TypeError):
        print(
            f"Error: Unexpected response format from Ollama API. Following is the raw response text: {response.text[:200]}"
        )
        return False

    return True


def check_graph() -> bool:
    # Check if a sign-in token can be obtained
    try:
        get_token()
    except AUTH_EXCEPTIONS as e:
        print(f"Error acquiring token from Microsoft Sign-in: {e}")
        return False
    return True


def run_checks(url: str) -> bool:
    # run each check in order; stop at the first failure, deadlines check does not stop program on fail
    if not check_settings():
        return False
    if not check_ollama(url):
        return False
    if not check_graph():
        return False
    check_deadlines()
    return True
