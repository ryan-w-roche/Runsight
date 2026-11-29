from datetime import date

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.models.chat import ChatRequest
from app.models.health import FatigueRun
from app.services.chat import AssistantUnavailable, make_client, resolve_provider, stream_chat
from app.services.chat_tools import AnalysisScope
from app.services.runs import list_fatigue_runs
from app.services.viewer import viewer_from

router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("/fatigue", response_model=list[FatigueRun])
def get_fatigue(request: Request, start: date | None = None, end: date | None = None):
    return list_fatigue_runs(start, end, viewer_from(request))


@router.post("/chat")
def chat(request: Request, chat_request: ChatRequest, x_vercel_oidc_token: str | None = Header(default=None)):
    """Streams newline-delimited JSON events: status, delta (answer text), then done or error."""
    try:
        scope = AnalysisScope(chat_request.filters, viewer_from(request))
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    try:
        base_url, key, model = resolve_provider(x_vercel_oidc_token)
    except AssistantUnavailable as error:
        raise HTTPException(status_code=503, detail="The assistant is not configured on this server.") from error
    return StreamingResponse(stream_chat(chat_request, scope, make_client(base_url, key), model), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
