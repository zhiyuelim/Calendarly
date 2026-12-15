import os
from zoneinfo import ZoneInfo

import dotenv

dotenv.load_dotenv()

SG_OFFSET = "+08:00"  # Variable to use with iso strings fed to fetch function
SGT = "Singapore Standard Time"  # value used for timezone in event dictionary and "Prefer" key in headers fed to requests
TIMEZONE = ZoneInfo(
    "Asia/Singapore"
)  # TIMEZONE set to Singapore so "now" will always be in Singapore Time
DEADLINES_SUBSCRIPTION_ID = (
    os.getenv("DEADLINES_SUBSCRIPTION_ID", "")
).strip()  # if no ID was set this defaults to an empty string
