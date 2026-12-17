"""Stop only this checkout's loopback Uvicorn listener."""

from pathlib import Path
import psutil

backend = Path(__file__).resolve().parents[1] / "backend"
expected = [
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    "8765",
    "--no-access-log",
]
for socket in psutil.net_connections(kind="tcp4"):
    if (
        socket.status != psutil.CONN_LISTEN
        or socket.laddr != ("127.0.0.1", 8765)
        or not socket.pid
    ):
        continue
    process = psutil.Process(socket.pid)
    if (
        process.name().lower() == "python.exe"
        and process.cmdline()[1:] == expected
        and Path(process.cwd()).resolve() == backend
    ):
        process.terminate()
        process.wait(10)
        print("Stopped this studio server.")
        break
else:
    raise SystemExit("No matching studio server. Other processes were left running.")
