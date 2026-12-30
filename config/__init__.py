import os

APP_NAME = "招投标合规审查系统"
APP_VERSION = "3.0"
APP_TITLE = f"{APP_NAME} v{APP_VERSION}"

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database")
DB_PATH = os.path.join(DB_DIR, "rules.db")

SINGLE_INSTANCE_MUTEX_NAME = f"Local\\{APP_NAME}-{{9E8B5C3A-1F4D-4A7E-9B2C-6D8E5F4A3B2C}}"

WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 900
WINDOW_MIN_WIDTH = 1200
WINDOW_MIN_HEIGHT = 720

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".xlsx", ".xls"}
