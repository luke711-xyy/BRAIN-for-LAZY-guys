"""Paths for a user-owned, local, private Second Brain (no hard-coded account)."""
import os
from pathlib import Path
SKILL_ROOT = Path(__file__).resolve().parents[1]
DATA_HOME = Path(os.environ.get("SECOND_BRAIN_HOME", str(Path.home()/".local/share/second-brain-skill"))).expanduser().resolve()
VAULT = DATA_HOME/"vault"
STATE = DATA_HOME/"state"
RUNTIME = DATA_HOME/"runtime"
