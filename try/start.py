"""Starts everything on this computer without Docker, to try it out. Only this computer can connect.

Run: services/ai-service/.venv/Scripts/python.exe try/start.py   Stop: Ctrl+C
"""

import os
import subprocess
import tempfile
import time
from pathlib import Path

from dotenv import dotenv_values

HERE = Path(__file__).parent
ROOT = HERE.parent
DATA = HERE / "database"  # what you type while trying; private, not in git
POSTGRES = Path(os.environ.get("POSTGRES_BIN", "C:/Program Files/PostgreSQL/17/bin"))
SERVICES = {"identity": 5301, "learning": 5302, "ai": 5303}

private = dotenv_values(ROOT / ".env")
owner = {
    "PGHOST": "127.0.0.1",
    "PGPORT": private["DB_PORT"],
    "PGUSER": private["DB_OWNER"],
    "PGPASSWORD": private["DB_OWNER_PASSWORD"],
    "PGCLIENTENCODING": "UTF8",
}
env = os.environ | private | owner


def postgres(program: str, *options: str, check: bool = True) -> int:
    return subprocess.run([POSTGRES / program, *options], env=env, check=check, stdout=subprocess.DEVNULL).returncode


def python(service: str) -> Path:
    return ROOT / "services" / f"{service}-service" / ".venv" / "Scripts" / "python.exe"


def make_database() -> None:
    with tempfile.TemporaryDirectory() as folder:
        password = Path(folder) / "password"
        password.write_text(private["DB_OWNER_PASSWORD"])
        postgres("initdb", "-D", DATA, "-U", private["DB_OWNER"], "-A", "scram-sha-256",
                 f"--pwfile={password}", "-E", "UTF8", "--locale=C")


def make_tables() -> None:
    postgres("createdb", private["DB_NAME"])
    for file in sorted((ROOT / "database" / "migrations").glob("*.sql")):
        postgres("psql", "-q", "-v", "ON_ERROR_STOP=1", "-d", private["DB_NAME"], "-f", file)


is_new = not DATA.exists()
if is_new:
    make_database()
running = [subprocess.Popen([POSTGRES / "postgres", "-D", DATA, "-h", "127.0.0.1", "-p", private["DB_PORT"]])]
try:
    while postgres("pg_isready", "-q", check=False):
        if running[0].poll() is not None:
            raise SystemExit("The database did not start. Is something else using its port?")
        time.sleep(0.5)
    if is_new:
        make_tables()
    for service, port in SERVICES.items():
        command = [python(service), "-m", "uvicorn", "main:app", "--app-dir", "src", "--port", str(port)]
        running.append(subprocess.Popen(command, cwd=ROOT / "services" / f"{service}-service"))
    running.append(subprocess.Popen([python("ai"), "-m", "uvicorn", "website:app", "--port", "3400"], cwd=HERE))
    running[-1].wait()
except KeyboardInterrupt:
    pass
finally:
    for program in reversed(running[1:]):
        program.terminate()
    postgres("pg_ctl", "stop", "-D", DATA, "-m", "fast", check=False)
