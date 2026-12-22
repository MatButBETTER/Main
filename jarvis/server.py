import asyncio
import logging
import os

import requests
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

LM_STUDIO_URL = os.getenv(
    "LM_STUDIO_URL",
    "http://localhost:1234/v1/chat/completions",
)
LM_STUDIO_MODEL = os.getenv("LM_STUDIO_MODEL", "local-model")
REQUEST_TIMEOUT_SECONDS = 120

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()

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
                logger.warning("LM Studio rejected the request: %s", error)
                await websocket.send_json({
                    "type": "error",
                    "content": (
                        f"LM Studio rejected the request (HTTP {status_code}). "
                        "Check the selected model and server settings."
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
                ai_message = response_data["choices"][0]["message"]["content"]
                if not isinstance(ai_message, str):
                    raise ValueError("LM Studio returned a non-text response.")
            except (KeyError, IndexError, TypeError, ValueError):
                logger.exception("LM Studio returned an invalid chat response")
                await websocket.send_json({
                    "type": "error",
                    "content": "LM Studio returned an invalid chat response.",
                })
                continue

            await websocket.send_json({
                "type": "ai_response",
                "content": ai_message,
            })
    except WebSocketDisconnect:
        logger.info("Jarvis dashboard disconnected")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=25566)
