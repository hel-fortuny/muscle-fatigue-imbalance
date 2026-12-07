"""Start the local recorder and Expo web with a port assigned by the OS."""

import os
import shutil
import subprocess
from pathlib import Path
from threading import Thread

from werkzeug.serving import make_server

from backend import app, rec, recover_unfinished


def main() -> int:
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise SystemExit("Install Node.js and npm before starting the app.")

    frontend = Path(__file__).resolve().parent / "frontend"
    if not (frontend / "node_modules" / "expo").is_dir():
        raise SystemExit("Run npm install in the frontend directory first.")

    recover_unfinished()
    with make_server("127.0.0.1", 0, app, threaded=True) as server:
        api_url = f"http://127.0.0.1:{server.server_port}"
        print(f"Sensor recorder listening at {api_url}", flush=True)
        thread = Thread(target=server.serve_forever, name="recorder-http")
        thread.start()
        try:
            return subprocess.call(
                [npm, "run", "web"],
                cwd=frontend,
                env={**os.environ, "EXPO_PUBLIC_API_URL": api_url},
            )
        except KeyboardInterrupt:
            return 130
        finally:
            server.shutdown()
            thread.join()
            rec.close()


if __name__ == "__main__":
    raise SystemExit(main())
