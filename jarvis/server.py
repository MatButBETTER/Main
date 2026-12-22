import asyncio
import logging
import os
import secrets

import requests
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

LM_STUDIO_URL = os.getenv(
    "LM_STUDIO_URL",
    "http://localhost:1234/v1/chat/completions",
)
LM_STUDIO_MODEL = os.getenv("LM_STUDIO_MODEL", "local-model")
JARVIS_TOKEN = os.getenv("JARVIS_TOKEN", "")
JARVIS_HOST = os.getenv("JARVIS_HOST", "0.0.0.0")
JARVIS_PORT = int(os.getenv("JARVIS_PORT", "25566"))
JARVIS_TLS_CERTFILE = os.getenv("JARVIS_TLS_CERTFILE")
JARVIS_TLS_KEYFILE = os.getenv("JARVIS_TLS_KEYFILE")
REQUEST_TIMEOUT_SECONDS = 120

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    offered_protocols = websocket.headers.get("sec-websocket-protocol", "").split(",")
    provided_token = next(
        (
            protocol.strip()[len("bearer."):]
            for protocol in offered_protocols
            if protocol.strip().startswith("bearer.")
        ),
        "",
    )
    if not JARVIS_TOKEN or not provided_token or not secrets.compare_digest(
        provided_token,
        JARVIS_TOKEN,
    ):
        logger.warning("Rejected unauthenticated Jarvis WebSocket connection")
        await websocket.close(code=1008, reason="Invalid access token")
        return

    await websocket.accept(subprotocol="jarvis")

    try:
        while True:
            data = await websocket.receive_json()
            content = data.get("content") if isinstance(data, dict) else None
            if not isinstance(content, str) or not content.strip():
                await websocket.send_json({
                    "type": "error",
                    "content": "Send a non-empty message in the content field.",
                })
                continue

            if LM_STUDIO_URL.rstrip("/").endswith("/v1/completions"):
                payload = {
                    "model": LM_STUDIO_MODEL,
                    "prompt": (
                        "You are J.A.R.V.I.S., a helpful AI assistant.\n\n"
                        f"User: {content}\nAssistant:"
                    ),
                    "temperature": 0.7,
                }
            else:
                payload = {
                    "model": LM_STUDIO_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are J.A.R.V.I.S., a helpful AI assistant.",
                        },
                        {"role": "user", "content": content},
                    ],
                    "temperature": 0.7,
                }

            try:
                response = await asyncio.to_thread(
                    requests.post,
                    LM_STUDIO_URL,
                    json=payload,
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
                response.raise_for_status()
            except requests.HTTPError as error:
                status_code = error.response.status_code if error.response else "unknown"
                details = (
                    error.response.text.strip()[:500]
                    if error.response is not None
                    else str(error)
                )
                logger.warning("LM Studio rejected the request: %s", error)
                await websocket.send_json({
                    "type": "error",
                    "content": (
                        f"LM Studio rejected the request (HTTP {status_code}). "
                        f"{details}"
                    ),
                })
                continue
            except requests.RequestException as error:
                logger.warning("LM Studio request failed: %s", error)
                await websocket.send_json({
                    "type": "error",
                    "content": (
                        "Could not reach LM Studio. Check that its local server "
                        f"is running at {LM_STUDIO_URL}."
                    ),
                })
                continue

            try:
                response_data = response.json()
                if isinstance(response_data, dict) and "error" in response_data:
                    raise ValueError(str(response_data["error"]))
                choice = response_data["choices"][0]
                if isinstance(choice, dict) and "message" in choice:
                    ai_message = choice["message"]["content"]
                else:
                    ai_message = choice["text"]
                if not isinstance(ai_message, str):
                    raise ValueError("LM Studio returned a non-text response.")
            except (KeyError, IndexError, TypeError, ValueError) as error:
                logger.exception("LM Studio returned an invalid chat response")
                await websocket.send_json({
                    "type": "error",
                    "content": f"LM Studio returned an invalid response: {error}",
                })
                continue

            await websocket.send_json({
                "type": "ai_response",
                "content": ai_message,
            })
    except WebSocketDisconnect:
        logger.info("Jarvis dashboard disconnected")


if __name__ == "__main__":
    if bool(JARVIS_TLS_CERTFILE) != bool(JARVIS_TLS_KEYFILE):
        raise SystemExit("Set both JARVIS_TLS_CERTFILE and JARVIS_TLS_KEYFILE, or neither.")

    uvicorn_options = {
        "host": JARVIS_HOST,
        "port": JARVIS_PORT,
    }
    if JARVIS_TLS_CERTFILE and JARVIS_TLS_KEYFILE:
        uvicorn_options["ssl_certfile"] = JARVIS_TLS_CERTFILE
        uvicorn_options["ssl_keyfile"] = JARVIS_TLS_KEYFILE

    uvicorn.run(app, **uvicorn_options)
