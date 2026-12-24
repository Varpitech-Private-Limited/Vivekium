"""The Sarvam relay's two routes (AI_INTERVIEW_DESIGN 7.1, `services/voice_relay.py`).

* `relay_router`, mounted at `VOICE_RELAY_PATH`: the NDJSON events of one relay
  session. CloudFront sends this path to the voice-relay function (response
  streaming); it is authorised by the session's single-use token alone, sent
  in the `X-Voice-Token` header.
* `router`, mounted with the assessment routes: the candidate's audio chunks.
  Only the candidate the session was issued to, on that conversation, may post;
  anyone else, any other tenant included, gets 404.
"""
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, get_current_candidate
from app.core import kv
from app.services import voice_relay

relay_router = APIRouter()
router = APIRouter()

NOT_FOUND_DETAIL = "Voice session not found"
UNAVAILABLE_DETAIL = "Voice is not available right now. Please type your answer."
TOO_LARGE_DETAIL = "Audio chunk too large"


@relay_router.get("/sessions/{session_id}/events")
async def relay_events(
    session_id: uuid.UUID,
    # A header, never the query string, so no access log holds it.
    token: str = Header(alias="X-Voice-Token", min_length=16, max_length=128),
) -> StreamingResponse:
    try:
        relay = await voice_relay.claim(session_id.hex, token)
    except kv.KvUnavailable as exc:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from exc
    if relay is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_DETAIL)
    return StreamingResponse(
        voice_relay.stream_events(relay),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.post(
    "/conversations/{conversation_id}/voice/sessions/{session_id}/audio", status_code=204
)
async def post_audio_chunk(
    conversation_id: uuid.UUID,
    session_id: uuid.UUID,
    request: Request,
    chunk_seq: int = Header(alias="X-Chunk-Seq", ge=0),
    chunk_end: bool = Header(default=False, alias="X-Chunk-End"),
    user: CurrentUser = Depends(get_current_candidate),
) -> Response:
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > voice_relay.MAX_CHUNK_BYTES:
        raise HTTPException(status_code=413, detail=TOO_LARGE_DETAIL)
    body = await request.body()
    if len(body) > voice_relay.MAX_CHUNK_BYTES:
        raise HTTPException(status_code=413, detail=TOO_LARGE_DETAIL)
    try:
        await voice_relay.append_chunk(
            session_id.hex, conversation_id, user.user_id, chunk_seq, body, chunk_end
        )
    except voice_relay.SessionNotFound as exc:
        raise HTTPException(status_code=404, detail=NOT_FOUND_DETAIL) from exc
    except voice_relay.ChunkRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except kv.KvUnavailable as exc:
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from exc
    return Response(status_code=204)
