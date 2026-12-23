# Calendarly
[![CI](https://github.com/zhiyuelim/Calendarly/actions/workflows/ci.yml/badge.svg)](https://github.com/zhiyuelim/Calendarly/actions/workflows/ci.yml)

A local AI agent to manage your own Outlook calendar

## What can Calendarly do and what makes it different
With Calendarly, you no longer have to look through and update your Outlook calendars yourself. Simply prompt the agent using plain English and it will get it done for you! Calendarly uses a language model that runs locally through Ollama, so there are no paid API calls, and your requests aren't sent to an AI provider.

## Demo
![Calendarly demo](docs/demo.gif)

*Model waiting time shortened in the recording.*

### Features
1. Add timed, all-day and multi-day events to your Outlook calendar
2. Clash, past-date and start-end time checks before adding an event to your calendar
3. Reads events and deadlines for any date, and if one calendar fails, the other's results are still shown
4. Confirmation before any write
5. Startup checks: settings, Ollama running and the model installed, Microsoft sign-in, and the deadlines calendar (warning only)
6. Remote use via SSH (Tailscale recommended)

### Tech
- Python
- uv
- Ollama (qwen3.5:9b)
- Microsoft Graph
- MSAL
- ruff
- pytest
- mypy
- GitHub Actions

## How Calendarly Works
1. User types a request
2. The local model decides which tools to call using the details such as date
3. The Python code checks for the details and asks for confirmation for any write
4. The Python code reads from or writes to the user's Outlook calendar via the Microsoft Graph API (signed in with MSAL)
5. The model receives a result back from the code
6. The model then replies

## Agent Requirements
This agent has been tested on an NVIDIA RTX 3070 with 8 GB of VRAM while qwen3.5:9b used 5.6 GB running entirely on the GPU at Ollama's default 4096-token context.

If on a GPU with less VRAM, user can set `CALENDARLY_MODEL=qwen3.5:4b` in `.env` and run `ollama pull qwen3.5:4b`

Ensure HOST system has the following: 
1. Ollama
    - Install Ollama from Ollama's own website: ollama.com
2. qwen3.5:9b model 
    - run `ollama pull qwen3.5:9b`
    - In pyproject.toml under [tool.calendarly], the default is `qwen3.5:9b`. Should the user want to change to another model, simply override the default using the `CALENDARLY_MODEL` variable in `.env` and follow the commented instructions.
    - If the user has changed to a different model, run `ollama pull <model-name-here>`
3. NVIDIA GPU
4. OpenSSH Server
    - Go to Settings -> System -> Optional Features -> Search for OpenSSH Server and Install
    - run in PowerShell as Administrator:
        - run `Start-Service sshd`
        - run `Set-Service -Name sshd -StartupType Automatic`
        - Check for firewall rules by running `Get-NetFirewallRule -Name *OpenSSH-Server*` and ensure that the rule Enabled is listed as True
5. Git

Ensure REMOTE system has the following:
1. OpenSSH Client (built into macOS and Windows 10/11)

Ensure Microsoft app registration is done before proceeding with setting up the agent (One-Time Procedure)

## Microsoft app registration
1. Go to entra.microsoft.com, signed in with an account that has a directory (e.g. via Azure for Students).
2. Go to App registrations → New registration. 
    - If unable to find, simply type in "registrations" in the searchbar found at the top of the browser
    - For supported account types, choose the option including personal Microsoft accounts
3. Leave the redirect URI field empty → Register.
4. Copy the Application (client) ID.
    - Keep this somewhere for easy access down the road
5. Under Authentication, set Allow public client flows to Yes → Save.

## Guide for setting up the *HOST* Machine
*Steps 1 to 3 should be completed regardless of which machine user plans to run the agent on*
1. Get the code:
    - run `git clone https://github.com/zhiyuelim/Calendarly.git`
    - run `cd Calendarly`
2. Install uv: 
    - run `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
    - restart the terminal after this step else setup will fail
3. Provide the agent your client ID (from the app registration step above): 
    - run `Copy-Item .env.example .env`
    - input the required values (GRAPH_CLIENT_ID)
4. Providing the ID for a separate deadlines calendar (*This step is optional, only do this step if you would like to read deadlines from a separate subscribed calendar*)
    - Head to Graph Explorer, https://developer.microsoft.com/en-us/graph/graph-explorer, sign in and run a GET query with the API https://graph.microsoft.com/v1.0/me/calendars
        - If user encounters an access error, go over to "Modify permissions" tab and consent to "Calendars.Read.Shared" (This does not change the agent's permissions)
    - Under Response preview, all of the user's calendars will be listed
        - Find the additional calendar of interest and copy down the id under the key "id", this is the DEADLINES_SUBSCRIPTION_ID
        - Uncomment and paste the raw ID exactly as shown in the .env file
    - On startup, the deadline ID will be checked and will provide a warning if it has been set wrongly
5. If planning to run the agent on HOST machine:
    - run `uv run main.py`

## Guide for use on *REMOTE* Machine
### On *HOST* machine:
1. get the required IP addresses with `ipconfig`
    - If using Tailscale, 100.x.x.x
    - Else, IPv4 Address
2. Get the login name:
    run `whoami`
    - Take down the part after the backslash 
    - This will be used later on for access on remote machine
3. Only proceed with this step once setup is done on Terminal of respective remote machines and before running the agent
    On the *HOST* Machine's Administrator PowerShell:
    1.  run `Add-Content -Path "C:\ProgramData\ssh\administrators_authorized_keys" -Value "<user-public-key from-step-3-On-REMOTE-Machine>"` 
        - If on a standard account instead, replace the file path with `C:\Users\<user>\.ssh\authorized_keys` and use this path for steps 1 and 3
    2. For Administrator accounts (*standard accounts skip this step*):
        - run `icacls.exe "C:\ProgramData\ssh\administrators_authorized_keys" /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"` 
        - This locks the permissions, else SSH will ignore the file 
    3. run `Get-Content "C:\ProgramData\ssh\administrators_authorized_keys"` and ensure that the public key from the remote machine is printed once
    4. Before proceeding from this point, run `ssh <user-login-name-here>@<desktop-IP>` on *REMOTE machine* and ensure that there is no password required other than any keyphrase set earlier on
    5. run `notepad C:\ProgramData\ssh\sshd_config`
    6. Find #PasswordAuthentication yes and change it to PasswordAuthentication no
        - Save using Ctrl+S and close the Notepad
    7. In the PowerShell, run `Restart-Service sshd`

### On *REMOTE* machine: 
- *Mac* Users 
    - On *Mac's* terminal:
        1. run `ssh <user-login-name-here>@<desktop-IP>`
            - For first time use, the terminal will ask for yes/no. Enter yes to record the desktop's identity for protection against any unexpected changes down the line
        2. Enter Windows Password
            - Depending on user's account type enter the following:
                1. Microsoft Account: Microsoft Account Password
                2. Local Account: Local Account's Password
                3. Local Account with no password: Set a password first or skip straight to step 3
            - After providing password, terminal will switch to the desktop's prompt, to exit enter `exit`
        3. Switch to SSH keys (on the Mac's prompt):
            1. run `ssh-keygen -t ed25519`
            2. run `cat ~/.ssh/id_ed25519.pub`
                - This shows the public key. Copy the key.
    - Running the Agent on the *Mac*:
        1. run `ssh <user-login-name-here>@<desktop-IP>`
        2. run `cd <path-where-code-is-saved-on-the-desktop>`
        3. run `uv run main.py`

- *Windows* Users 
    - On *Windows'* command prompt:
        1. run `ssh <user-login-name-here>@<desktop-IP>`
            - For first time use, the terminal will ask for yes/no. Enter yes to record the desktop's identity for protection against any unexpected changes down the line
        2. Enter Windows Password
            - Depending on user's account type enter the following:
                1. Microsoft Account: Microsoft Account Password
                2. Local Account: Local Account's Password
                3. Local Account with no password: Set a password first or skip straight to step 3
            - After providing password, terminal will switch to the desktop's prompt, to exit enter `exit`
        3. Switch to SSH keys (on the remote machine's prompt):
            1. run `ssh-keygen -t ed25519`
            2. run `type %USERPROFILE%\.ssh\id_ed25519.pub`
                - This shows the public key. Copy the key.
    - Running the Agent on *Windows*:
        1. run `ssh <user-login-name-here>@<desktop-IP>`
        2. run `cd <path-where-code-is-saved-on-the-desktop>`
        3. run `uv run main.py`

*If user plans to connect via Tailscale follow the instructions for setting up below (Recommended)*
## Guide for *REMOTE* use via Tailscale
1. Install Tailscale on both *HOST* and *REMOTE* machines:
    - Go to tailscale.com/download and download for respective operating systems
2. Sign in to Tailscale on *HOST* and *REMOTE* machines
    - Choose an account with 2FA for better security
    - Sign in to the *SAME* account on all devices
    - Before proceeding past Step 2: 
        1. Check that devices to be used appear on the admin console (login.tailscale.com)
        2. Note the desktop address under the "addresses" column (100.x.x.x) - this will be used for SSH login later on
3. Disable key expiry for the *HOST*:
    - Admin console → Machines → the desktop's ... menu → Disable key expiry
4. Turn on "Run unattended" on the *HOST*:
    - tray icon → Settings or Preferences
5. Test the setup:
    - On your home network:
        - run `ssh <user-login-name-here>@<desktop-Tailscale-IP>` 
        - user-login-name is the same as that from Step 2 on *HOST* machine under the guide for remote use above
        - exit the desktop's prompt by typing `exit` and enter
    - On your mobile hotspot (this simulates use away from home):
        - run `ssh <user-login-name-here>@<desktop-Tailscale-IP>` 
        - If successful, user should be able to access desktop's prompt similar to how it did when on the home network
6. Running the agent:
    - run `ssh <user-login-name-here>@<desktop-Tailscale-IP>`
    - run `cd <path-where-code-is-saved-on-the-desktop>`
    - run `uv run main.py`
7. EXTRA SECURITY (*look into this section only when Step 5 is done successfully*):
    On *HOST* administrator PowerShell:
    - Should user want to limit access to just the Tailscale IP, run `Set-NetFirewallRule -Name OpenSSH-Server-In-TCP -RemoteAddress 100.64.0.0/10`
    - To undo this:
        - run `Set-NetFirewallRule -Name OpenSSH-Server-In-TCP -RemoteAddress Any`
    Test on *REMOTE* machine terminal: 
    - run `ssh <user-login-name-here>@<desktop-IP>`
        - First with the desktop's Tailscale IP (100.x.x.x) - this should proceed as intended
        - Second with the desktop's IPv4 address - this should timeout if the access has been restricted

## Running the program
- On the *first* run on the host machine, the program prints a code and the microsoft.com/devicelogin link; sign in once, and later runs are silent
- Ensure Ollama is running on *host* machine before use

## Adding an Event
To add an event to the user's calendar, the agent utilises the add_event tool
1. Required Information:
    - title, date
    - if event added is not all_day, start and end to be provided as well
2. Optional Information: 
    - venue, end_date, all_day
    - for all day events, end_date is the last day inclusive
3. Example prompt: 
    - Add a meeting for tomorrow from 1pm to 2pm taking place at school
    - Add an all day event called exam week from Monday to Friday
4. What happens:
    - The tool first conducts a series of checks on the parameters provided:
        1. Is the end provided earlier than or same as the start? (non-all-day events) / Is end_date before the event date? (for all-day events)
            - If yes, the tool returns an error and the model will either retry with end_date if the event ends on a later day or ask the user for the correct details.
        2. Is the start date in the past?
            - For all day events, only dates are checked so an event today won't be flagged
            - If yes, the tool will ask for a user input (y/n) on whether they wish to proceed. The user input prompt will persist until a valid input is given. On 'n', the agent will then prompt the user for the correct date.
        3. Are there any clashes with pre-existing events?
            - For all day events, clash check covers whole day(s) and lists any busy events
            - If yes, all clashes will be displayed and the tool will ask for a user input (y/n) if they want to proceed despite known clashes. The user input prompt will persist until a valid input is given.
            - Any events that have been marked as "Free" or cancelled will not count.
            - Deadlines do not count as they are in a separate calendar.
            - If the check fails (e.g. Timeout Error) the tool will carry on without the check.
    - If user chooses to proceed or no clash exists at all, a prompt will display the event details and ask for y/n
    - On 'y', the tool will write directly to Outlook
    - All-day events are saved as "Free" and won't trigger any clash warnings down the line when adding other events.

## Reading Events from Calendar
To get events and deadlines from the user's calendars, the agent makes use of the get_events tool
1. Required Information: 
    - date    
2. Example prompt: 
    - What do I have on tomorrow
3. Optional Setup for Extra Deadlines Calendar
    - if user wishes to have deadline information as well, provide the ID in .env and follow instructions as seen from Step 4 in the setup for *HOST* machine

On success, the agent will read back all the active events and deadlines on the date of interest under their respective headings. If at any point the fetch from calendar fails, the agent will mention which calendar's fetch failed while also reporting whatever has been retrieved successfully.

Deadlines are usually "All day" events so most show no specific due time.

## TO NOTE:
1. On each event add, the agent will provide a confirmation message with all the details to be saved, do double check before confirming.
2. While agent is able to understand relative dates, it usually asks when user prompts for "next <weekday>"; dates beyond the next 7 days are less reliable; exact dates are always the safest.
3. Use remote access only on same home network or via Tailscale. NEVER port-forward port 22.
4. token_cache.json gives access to the user's calendar. It's excluded by .gitignore; never share or commit it.
5. Always ensure that personal information (e.g. client ID) are stored in .env and that .env is excluded using .gitignore
6. If adding any other dependencies, user can run `uv add <package>`, NEVER use pip install as it bypasses the .toml and .lock files and on next sync will not appear

## Ending the Session
- Should user want to end the session, simply type "stop" and enter or Ctrl + C 
- If on a remote machine type "exit" and enter 

## Running the tests
*The tests are fully mocked; no Ollama, Microsoft sign-in or `.env` needed*
- Install dev dependencies
    ```bash
    uv sync --locked
    ```
- Run the test commands

    ```bash
    uv run ruff format --check .
    uv run ruff check .
    uv run mypy
    uv run pytest
    ```