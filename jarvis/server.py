import json
import logging
import os

import httpx
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

LM_STUDIO_URL = os.getenv(
    "LM_STUDIO_URL",
    "http://localhost:1234/v1/chat/completions",
)
LM_STUDIO_MODEL = os.getenv("LM_STUDIO_MODEL", "local-model")
JARVIS_HOST = os.getenv("JARVIS_HOST", "0.0.0.0")
JARVIS_PORT = int(os.getenv("JARVIS_PORT", "25566"))
REQUEST_TIMEOUT_SECONDS = 120
JARVIS_SYSTEM_PROMPT = (
    "Call yourself J.A.R.V.I.S and reply in a formal tone. "
    "Reply with short but useful answers and don't act kind or arrogant."
)
MAX_CONTEXT_MESSAGES = 6

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()


def get_streamed_content(chunk: dict) -> str:
    if "error" in chunk:
        raise ValueError(str(chunk["error"]))

    choices = chunk.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return ""

    choice = choices[0]
    delta = choice.get("delta")
    content = delta.get("content") if isinstance(delta, dict) else choice.get("text")
    return content if isinstance(content, str) else ""


def get_recent_context(history: object) -> list[dict[str, str]]:
    if not isinstance(history, list):
        return []

    messages = []
    for item in history[-MAX_CONTEXT_MESSAGES:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if (
            isinstance(role, str)
            and role in {"user", "assistant"}
            and isinstance(content, str)
        ):
            messages.append({"role": role, "content": content})
    return messages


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

            context = get_recent_context(
                data.get("history") if isinstance(data, dict) else None
            )
            if LM_STUDIO_URL.rstrip("/").endswith("/v1/completions"):
                conversation = [
                    f"{'User' if message['role'] == 'user' else 'Assistant'}: "
                    f"{message['content']}"
                    for message in context
                ]
                conversation.append(f"User: {content}")
                conversation_text = "\n".join(conversation)
                payload = {
                    "model": LM_STUDIO_MODEL,
                    "prompt": (
                        f"{JARVIS_SYSTEM_PROMPT}\n\n"
                        f"{conversation_text}\nAssistant:"
                    ),
                    "temperature": 0.7,
                    "stream": True,
                }
            else:
                payload = {
                    "model": LM_STUDIO_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": JARVIS_SYSTEM_PROMPT,
                        },
                        *context,
                        {"role": "user", "content": content},
                    ],
                    "temperature": 0.7,
                    "stream": True,
                }

            try:
                async with httpx.AsyncClient(
                    timeout=REQUEST_TIMEOUT_SECONDS
                ) as client:
                    async with client.stream(
                        "POST", LM_STUDIO_URL, json=payload
                    ) as response:
                        if response.is_error:
                            details = (
                                (await response.aread())
                                .decode("utf-8", errors="replace")
                                .strip()[:500]
                            )
                            logger.warning(
                                "LM Studio rejected the request with HTTP %s",
                                response.status_code,
                            )
                            await websocket.send_json({
                                "type": "error",
                                "content": (
                                    "LM Studio rejected the request "
                                    f"(HTTP {response.status_code}). {details}"
                                ),
                            })
                            continue

                        async for line in response.aiter_lines():
                            if not line.startswith("data:"):
                                continue

                            data = line[5:].strip()
                            if data == "[DONE]":
                                break

                            try:
                                chunk = json.loads(data)
                                if not isinstance(chunk, dict):
                                    raise ValueError(
                                        "LM Studio returned an invalid stream chunk."
                                    )
                                chunk_content = get_streamed_content(chunk)
                            except (json.JSONDecodeError, ValueError) as error:
                                logger.warning(
                                    "LM Studio returned an invalid stream chunk: %s",
                                    error,
                                )
                                await websocket.send_json({
                                    "type": "error",
                                    "content": (
                                        "LM Studio returned an invalid response: "
                                        f"{error}"
                                    ),
                                })
                                break

                            if chunk_content:
                                await websocket.send_json({
                                    "type": "ai_chunk",
                                    "content": chunk_content,
                                })

                        await websocket.send_json({"type": "ai_done"})
            except httpx.RequestError as error:
                logger.warning("LM Studio request failed: %s", error)
                await websocket.send_json({
                    "type": "error",
                    "content": (
                        "Could not reach LM Studio. Check that its local server "
                        f"is running at {LM_STUDIO_URL}."
                    ),
                })
                continue

    except WebSocketDisconnect:
        logger.info("Jarvis dashboard disconnected")


if __name__ == "__main__":
    uvicorn.run(app, host=JARVIS_HOST, port=JARVIS_PORT)
