"""Development token server for the College Counsellor Flutter frontend.

Mints LiveKit access tokens following LiveKit's standard token-endpoint schema
(POST /getToken -> {server_url, participant_token}) and injects explicit agent
dispatch so the "my-agent" worker is dispatched into the room the student joins.

Run it with:

    uv run python src/token_server.py

This is a development helper. In production you would host a secured token
endpoint and must never ship your LIVEKIT_API_SECRET to the client.
"""

import logging
import os
import uuid

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from livekit import api
from pydantic import BaseModel

load_dotenv(".env.local")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("token-server")

# Must match agent_name on @server.rtc_session(...) in agent.py.
AGENT_NAME = "my-agent"

app = FastAPI(title="College Counsellor Token Server")

# Allow any origin so the Flutter web build (served from a different port) can
# call the endpoint during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TokenRequest(BaseModel):
    room_name: str | None = None
    participant_identity: str | None = None
    participant_name: str | None = None


class TokenResponse(BaseModel):
    server_url: str
    participant_token: str
    room_name: str


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise HTTPException(
            status_code=503,
            detail=f"{name} is not set. Copy .env.example to .env.local and fill it in.",
        )
    return value


def create_token(room_name: str, identity: str, name: str) -> str:
    token = (
        api.AccessToken(
            _require_env("LIVEKIT_API_KEY"), _require_env("LIVEKIT_API_SECRET")
        )
        .with_identity(identity)
        .with_name(name)
        .with_grants(api.VideoGrants(room_join=True, room=room_name))
        # Explicit agent dispatch: the named agent only joins rooms whose token
        # requests it. This is applied when the room is first created.
        .with_room_config(
            api.RoomConfiguration(
                agents=[api.RoomAgentDispatch(agent_name=AGENT_NAME)],
            )
        )
    )
    return token.to_jwt()


@app.post("/getToken", response_model=TokenResponse)
async def get_token(body: TokenRequest) -> TokenResponse:
    room_name = body.room_name or f"counsellor-{uuid.uuid4().hex[:8]}"
    identity = body.participant_identity or f"student-{uuid.uuid4().hex[:8]}"
    name = body.participant_name or "Prospective Student"
    jwt = create_token(room_name, identity, name)
    logger.info("Issued token: identity=%s room=%s", identity, room_name)
    return TokenResponse(
        server_url=_require_env("LIVEKIT_URL"),
        participant_token=jwt,
        room_name=room_name,
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("TOKEN_SERVER_PORT", "8080"))
    logger.info("Starting token server on http://0.0.0.0:%d (POST /getToken)", port)
    uvicorn.run(app, host="0.0.0.0", port=port)
