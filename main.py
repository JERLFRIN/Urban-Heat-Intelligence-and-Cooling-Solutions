import os
from pathlib import Path
from backend.api import app

if os.getenv("VERCEL") or os.getenv("DB_PATH"):
    app.state.db_path = Path(os.getenv("DB_PATH", "/tmp/urban_heat.db"))