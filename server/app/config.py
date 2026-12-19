import os
from pathlib import Path


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).lower() in {"1", "true", "yes", "on"}


API_AUTH_TOKEN = os.getenv("API_AUTH_TOKEN", "").strip()
FRONTEND_ORIGINS = {
    item.strip()
    for item in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173,"
        "http://localhost:8080,http://127.0.0.1:8080,http://raspi.local:8080",
    ).split(",")
    if item.strip()
}
SERVER_HOST = os.getenv("SERVER_HOST", "0.0.0.0")
SERVER_PORT = _int("SERVER_PORT", 8000)
HEADLESS = _bool("HEADLESS", True)
DEBUG = _bool("DEBUG", False)
VIEWPORT_WIDTH = _int("VIEWPORT_WIDTH", 1280)
VIEWPORT_HEIGHT = _int("VIEWPORT_HEIGHT", 720)
USER_AGENT = os.getenv("USER_AGENT", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36")
DEFAULT_ACTION_TIMEOUT_MS = _int("DEFAULT_ACTION_TIMEOUT_MS", 15000)
DEFAULT_NAVIGATION_TIMEOUT_MS = _int("DEFAULT_NAVIGATION_TIMEOUT_MS", 30000)
MAX_EXECUTION_SECONDS = _int("MAX_EXECUTION_SECONDS", 1800)
MAX_OPERATION_RETRIES = _int("MAX_OPERATION_RETRIES", 3)
MAX_OPERATION_ATTEMPTS = _int("MAX_OPERATION_ATTEMPTS", 50)
TRACE_ALL_EXECUTIONS = _bool("TRACE_ALL_EXECUTIONS", False)
LOG_RETENTION_DAYS = _int("LOG_RETENTION_DAYS", 30)
TRACE_RETENTION_DAYS = _int("TRACE_RETENTION_DAYS", 30)
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
FLOW_DIRECTORY = Path(os.getenv("FLOW_DIRECTORY", "flow_definitions")).expanduser()
if not FLOW_DIRECTORY.is_absolute():
    FLOW_DIRECTORY = (REPOSITORY_ROOT / FLOW_DIRECTORY).resolve()
LOG_DIRECTORY = Path(os.getenv("LOG_DIRECTORY", "./data/logs"))
TRACE_DIRECTORY = Path(os.getenv("TRACE_DIRECTORY", "./data/traces"))
DEFAULT_BROWSER_PROFILE_DIR = Path("./data/browser_profile")
BROWSER_PROFILE_DIR = Path(os.getenv("BROWSER_PROFILE_DIR", str(DEFAULT_BROWSER_PROFILE_DIR)))
CHROMIUM_EXECUTABLE_PATH = os.getenv("CHROMIUM_EXECUTABLE_PATH", "").strip() or None
BROWSER_PROFILE_NAME = os.getenv("BROWSER_PROFILE_NAME", "Default").strip()
UBLOCK_EXTENSION_DIR = os.getenv("UBLOCK_EXTENSION_DIR", "")
ALLOWED_NAVIGATION_DOMAINS = {
    item.strip().lower()
    for item in os.getenv("ALLOWED_NAVIGATION_DOMAINS", "").split(",")
    if item.strip()
}
