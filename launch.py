"""Start or stop the local service without touching other Python processes."""

import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

import local_db

ROOT = local_db.ROOT
LOCAL = local_db.LOCAL
URL = "http://127.0.0.1:8056/"
STOP = LOCAL / "stop.flag"
os.chdir(ROOT)


def alive():
    try:
        with urllib.request.urlopen(URL + "health/", timeout=2) as r:
            return r.read() == b"pizza-app"
    except OSError:
        return False


def run():
    if not alive():
        local_db.init()
        for args in [["migrate", "--noinput"], ["seed"]]:
            subprocess.run([sys.executable, "manage.py", *args], check=True)
        STOP.unlink(missing_ok=True)
        with (LOCAL / "web.log").open("ab") as log:
            proc = subprocess.Popen(
                [sys.executable, "launch.py", "serve"],
                cwd=ROOT,
                creationflags=subprocess.CREATE_NO_WINDOW,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
            )
        for _ in range(90):
            if alive():
                break
            if proc.poll() is not None:
                raise RuntimeError("См. .local/web.log")
            time.sleep(0.25)
        else:
            raise RuntimeError("Нет ответа сервера. См. .local/web.log")
    print(URL)
    if "--quiet" not in sys.argv:
        webbrowser.open(URL)


def serve():
    import threading

    from waitress import create_server

    from pizza.wsgi import application

    server = create_server(
        application,
        host="127.0.0.1",
        port=8056,
        threads=6,
        max_request_body_size=6 * 1024 * 1024,
        expose_tracebacks=False,
    )

    def watch():
        while not STOP.exists():
            time.sleep(0.4)
        server.close()

    threading.Thread(target=watch, daemon=True).start()
    server.run()


if __name__ == "__main__":
    if "serve" in sys.argv:
        serve()
    elif "stop" in sys.argv:
        if alive():
            STOP.touch()
            for _ in range(60):
                if not alive():
                    break
                time.sleep(0.25)
            if alive():
                raise RuntimeError("Сервер всё ещё занят")
        local_db.stop()
    else:
        run()
