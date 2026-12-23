from pathlib import Path
from dotenv import load_dotenv
from datetime import date

ROOT_DIR = Path(__file__).resolve().parent.parent

load_dotenv(ROOT_DIR / ".env")

MODEL = "gpt-5.4-mini"
MAX_STEPS = 5

DB_PATH = ROOT_DIR / "shop" / "shop.db"

CURRENT_DATE = date(2026, 12, 15)
REFUND_CUTOFF_DATE = date(2026, 12, 1)