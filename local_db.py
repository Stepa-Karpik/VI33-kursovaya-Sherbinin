"""Private local PostgreSQL cluster for the Windows distribution."""

import json
import os
import secrets
import subprocess
from pathlib import Path

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / ".local"
CONFIG = LOCAL / "config.json"
BIN = Path(os.environ.get("PG_BIN", r"C:\Program Files\PostgreSQL\17\bin"))
PORT = 55439


def pg(program, *args, check=True):
    with (LOCAL / "setup.log").open("ab") as out:
        return subprocess.run(
            [BIN / (program + ".exe"), *args],
            check=check,
            cwd=LOCAL,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=out,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )


def init():
    LOCAL.mkdir(exist_ok=True)
    if not CONFIG.exists():
        if (LOCAL / "pg").exists():
            raise RuntimeError("Отсутствует .local/config.json")
        sid = (
            subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"])
            .decode("ascii", "ignore")
            .strip()
            .split(",")[-1]
            .strip('"')
        )
        subprocess.run(
            [
                "icacls",
                str(LOCAL),
                "/inheritance:r",
                "/grant:r",
                "*" + sid + ":(OI)(CI)F",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        CONFIG.write_text(json.dumps({k: secrets.token_hex(32) for k in ("secret", "db", "owner")}))
    cfg = json.loads(CONFIG.read_text())
    if not (LOCAL / "pg/PG_VERSION").exists():
        tmp = LOCAL / "init.pw"
        try:
            tmp.write_text(cfg["owner"] + "\n")
            pg(
                "initdb",
                "-D",
                "pg",
                "-U",
                "pizza_owner",
                "--pwfile=init.pw",
                "--auth=scram-sha-256",
                "--locale=C",
                "-E",
                "UTF8",
            )
        finally:
            tmp.unlink(missing_ok=True)
        with (LOCAL / "pg/postgresql.conf").open("a") as f:
            f.write(
                f"\nlisten_addresses='127.0.0.1'\nport={PORT}\nlog_min_error_statement='panic'\n"
            )
    if pg("pg_ctl", "-D", "pg", "status", check=False).returncode:
        pg("pg_ctl", "-D", "pg", "-l", "postgres.log", "-w", "start")
    opt = dict(host="127.0.0.1", port=PORT, user="pizza_owner", password=cfg["owner"])
    with psycopg.connect(**opt, dbname="postgres", autocommit=True) as db:
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='pizza'").fetchone():
            db.execute(
                sql.SQL("CREATE ROLE pizza LOGIN PASSWORD {}").format(sql.Literal(cfg["db"]))
            )
        for name in ["pizza", "test_pizza"]:
            if not db.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,)).fetchone():
                db.execute(sql.SQL("CREATE DATABASE {} OWNER pizza").format(sql.Identifier(name)))
            db.execute(
                sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name))
            )


def stop():
    if (LOCAL / "pg/postmaster.pid").exists():
        pg("pg_ctl", "-D", "pg", "-m", "fast", "-w", "stop")


if __name__ == "__main__":
    init()
