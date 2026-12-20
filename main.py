import json
import sys
from typing import Any

import requests

from checks import run_checks
from config import MODEL, OLLAMA_CHAT_URL
from rebuild import message_build
from tools_graph import run_tool, tools

MAX_TURNS = 8
MAX_STEPS = 10

messages = [message_build()]  # build system prompt


try:
    # Early check to shield against misconfigurations and connectivity issues
    if not run_checks(OLLAMA_CHAT_URL):
        sys.exit(1)

    while True:
        user_input = input("User: ").strip()  # Get user input

        if (
            user_input.lower() == "stop"
        ):  # Stopping the session if the user types "stop"
            break

        if user_input == "":  # Empty input handling
            continue

        # Message history management for keeping a small context window
        user_positions = [i for i, m in enumerate(messages) if m.get("role") == "user"]

        if (
            len(user_positions) >= MAX_TURNS
        ):  # delete earlier messages on each new turn so at most MAX_TURNS turns are kept if limit is met
            to_cut = len(user_positions) - MAX_TURNS + 1
            cut = user_positions[to_cut]
            del messages[1:cut]

        turn_start = len(
            messages
        )  # Marker for where messages start at for current turn and indicates from where onwards to delete from messages

        messages.append(
            {"role": "user", "content": user_input}
        )  # Append the user input to conversation history

        messages[0] = (
            message_build()
        )  # rebuild system prompt on each turn such that current time stays fresh

        reply_message = (
            None  # Set up a variable to hold the reply message from the model
        )
        # Set a cap on tool rounds per message, step used after loop for rollback check
        for step in range(MAX_STEPS):  # noqa: B007
            body: dict[str, Any] = {
                "model": MODEL,
                "messages": messages,
                "tools": tools,
                "stream": False,
            }

            try:  # Shield against connection failures and timeouts
                response = requests.post(OLLAMA_CHAT_URL, json=body, timeout=(5, 120))
            except requests.exceptions.RequestException:
                print(
                    f"Error connecting to Ollama API at {OLLAMA_CHAT_URL}. Please check the provided URL and your network connection."
                )
                reply_message = None
                break

            if response.status_code != 200:  # If status_code is not normal / expected
                try:  # Shield against missing 'error' key, non-json response
                    error_message = response.json()["error"]
                except (ValueError, KeyError, TypeError):
                    error_message = response.text
                print(
                    f"Error: Ollama API returned status code {response.status_code}, with message: {error_message}."
                )
                reply_message = None
                break

            try:  # Shield against missing 'message' key, non-json response
                reply_message = response.json()["message"]
            except (ValueError, KeyError, TypeError):
                print(
                    f"Error: Unexpected response format from Ollama API. Following is the raw response text: {response.text[:200]}"
                )
                reply_message = None
                break

            if not isinstance(reply_message, dict):  # If reply is not a dictionary
                print(
                    f"Error: Unexpected message format from Ollama API. Expected a dictionary but got: {str(reply_message)[:200]}."
                )
                reply_message = None
                break

            messages.append(reply_message)

            calls = reply_message.get("tool_calls", [])

            if (
                not isinstance(calls, list) or not calls
            ):  # Stop if calls is missing, empty or not a list
                break  # Exit the loop if there are no tool calls

            # Proceed to run tool_calls
            for call in calls:
                # Shields against missing keys, missing values and wrong data types
                try:
                    functions = call.get("function", {})
                    name = functions.get("name", None)
                    args = functions.get("arguments", {})
                except AttributeError:
                    messages.append(
                        {
                            "role": "tool",
                            "tool_name": "unknown",
                            "content": f"Error: Invalid tool call format in the model's response: {call}",
                        }
                    )
                    continue

                if not name:
                    messages.append(
                        {
                            "role": "tool",
                            "tool_name": "unknown",
                            "content": f"Error: Tool call missing 'name' field in the model's response: {call}",
                        }
                    )
                    continue

                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        result = (
                            f"Error: Invalid JSON arguments for tool '{name}': {args}"
                        )
                        messages.append(
                            {"role": "tool", "tool_name": name, "content": result}
                        )
                        print(result + " (skipping tool call)")
                        continue

                print("[tool called]", name, args)  # show what was called to the user

                result = run_tool(name, args)
                messages.append(
                    {"role": "tool", "tool_name": name, "content": str(result)}
                )
        else:  # when all MAX_STEPS rounds are finished with no break
            print("Step limit reached.")
            continue  # skip final print

        if (
            reply_message is None
        ):  # reply_message is set to None in for loop when error encountered
            if (
                step == 0
            ):  # if still on first step when error was encountered and no tools had run yet
                del messages[
                    turn_start:
                ]  # delete anything added to messages history from start of turn
            else:
                print(
                    "Tools ran and any actions shown above went through, model did not respond..."
                )  # Inform user that only actions that were shown were run
        else:
            reply_content = reply_message.get("content", None)
            if reply_content:  # Shield against no "content" in agent response
                print(f"Agent: {reply_content}")
            else:
                print("Agent: [No content in the model's response]")

except (
    KeyboardInterrupt,
    EOFError,
):  # account for keyboard interrupt and EOFError e.g. Ctrl + C or Ctrl + Z and enter
    print("\nExiting...")
    sys.exit(0)
