import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

BACKEND = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    db_path: Path = BACKEND / 'data' / 'hrms.sqlite3'
    gemini_api_key: str = field(default='', repr=False)
    gemini_model: str = 'gemini-3.5-flash'
    cookie_secure: bool = False

    @classmethod
    def load(cls):
        env = {**dotenv_values(BACKEND / '.env'), **os.environ}
        path = Path(env.get('HRMS_DB_PATH') or cls.db_path)
        return cls(
            db_path=BACKEND / path,
            gemini_api_key=(env.get('GEMINI_API_KEY') or '').strip(),
            gemini_model=(env.get('GEMINI_MODEL') or cls.gemini_model).strip(),
            cookie_secure=(env.get('HRMS_COOKIE_SECURE') or '').lower() == 'true',
        )
