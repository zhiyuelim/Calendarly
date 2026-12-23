import os
import tomllib
from pathlib import Path
from zoneinfo import ZoneInfo

import dotenv

# only place where .env is loaded
dotenv.load_dotenv()

# fixed Ollama URL since everything is running through the same machine on its default port
OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"

# set up the cache file
CACHE_FILE = Path(__file__).parent / "token_cache.json"

# the default model used if none is provided
DEFAULT_MODEL = "qwen3.5:9b"


def load_model(config_path: Path) -> str:
    # getting the name of model to be used
    model = (
        os.getenv("CALENDARLY_MODEL", "")
    ).strip()  # read from .env first, default to an empty string if not set
    if model:
        return model
    try:  # shield against missing or unreadable file, invalid TOML, missing key and wrong structure, wrong type and blank values
        with open(config_path, "rb") as f:
            model = tomllib.load(f)["tool"]["calendarly"]["model"]
        if not isinstance(model, str):
            raise TypeError
        elif not model.strip():
            raise ValueError
    except (OSError, KeyError, TypeError, ValueError):
        print(
            "Model name not found. Check your model under [tool.calendarly] in pyproject.toml. Using default model name now."
        )
        model = DEFAULT_MODEL
    return model.strip()  # remove leading and trailing white spaces


# config path for getting model name if no override exists
CONFIG_PATH = Path(__file__).parent / "pyproject.toml"
# assign to module level MODEL
MODEL = load_model(CONFIG_PATH)
# timezones and deadline ID setup
SG_OFFSET = "+08:00"  # Variable to use with iso strings fed to fetch function
SGT = "Singapore Standard Time"  # value used for timezone in event dictionary and "Prefer" key in headers fed to requests
TIMEZONE = ZoneInfo(
    "Asia/Singapore"
)  # TIMEZONE set to Singapore so "now" will always be in Singapore Time
DEADLINES_SUBSCRIPTION_ID = (
    os.getenv("DEADLINES_SUBSCRIPTION_ID", "")
).strip()  # if no ID was set this defaults to an empty string
