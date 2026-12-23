from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import uvicorn

from server import JARVIS_HOST, JARVIS_PORT, app

JARVIS_DIRECTORY = Path(__file__).resolve().parent
PAGE_PORT = 8000


def main() -> None:
    page_handler = partial(
        SimpleHTTPRequestHandler,
        directory=str(JARVIS_DIRECTORY),
    )
    page_server = ThreadingHTTPServer(("0.0.0.0", PAGE_PORT), page_handler)
    page_thread = Thread(target=page_server.serve_forever, daemon=True)
    page_thread.start()

    print(f"Jarvis page is serving on port {PAGE_PORT}.", flush=True)
    print(f"Jarvis API is starting on port {JARVIS_PORT}.", flush=True)
    print("Open http://<computer-LAN-IP>:8000/ from another device.", flush=True)
    print("Press Ctrl+C to stop both servers.", flush=True)

    try:
        uvicorn.run(app, host=JARVIS_HOST, port=JARVIS_PORT)
    finally:
        page_server.shutdown()
        page_server.server_close()
        page_thread.join()


if __name__ == "__main__":
    main()
