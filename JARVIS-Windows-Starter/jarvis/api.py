from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
import logging
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from typing import Literal

from .conversation import ConversationEngine, OpenRouterError
from io import BytesIO
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from .voice import VoiceService
from .config import load_config
from .agents.scout.scout import Scout
from .file_tools import (
    open_path,
    _is_sensitive,
    _is_reparse_point,
)
from .windows_tools import launch_chrome
logging.basicConfig(level=logging.INFO)

logger = logging.getLogger("iris.api")
PROJECT_ROOT = Path(__file__).resolve().parents[2]

FRONTEND_DIST = (
    PROJECT_ROOT
    / "iris-desktop-ui"
    / "dist"
)
ALLOWED_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.scout = Scout(load_config())
    app.state.voice = VoiceService()
    app.state.conversation = ConversationEngine()

    logger.info("IRIS Scout API initialized.")
    logger.info("IRIS Voice API initialized.")
    logger.info("IRIS Conversation API initialized.")

    try:
        yield
    finally:
        try:
            await app.state.conversation.close()
            logger.info("IRIS conversation client closed.")
        finally:
            app.state.voice.close()
            logger.info("IRIS API shut down.")


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ConversationRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[ConversationMessage] = Field(default_factory=list)


app = FastAPI(
    title="IRIS Local API",
    description="Local API bridge to IRIS Scout intelligence.",
    version="1.1.0",
    lifespan=lifespan,
)

@app.get("/")
def root():
    index_file = FRONTEND_DIST / "index.html"

    if index_file.is_file():
        return FileResponse(index_file)

    return {
        "application": "IRIS",
        "message": "IRIS Local API is running.",
        "health": "/api/health",
        "documentation": "/docs",
        "dashboard": "Production frontend not built.",
    }


app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost"],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(ALLOWED_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def validate_browser_origin(request: Request, call_next):
    origin = request.headers.get("origin")

    if (
        request.method == "POST"
        and origin
        and origin not in ALLOWED_ORIGINS
    ):
        return HTTPExceptionResponseForbidden()

    return await call_next(request)


class ScoutRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)


class FolderListRequest(BaseModel):
    limit: int = Field(default=200, ge=1, le=500)

class LocalSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)


class OpenPathRequest(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    kind: str = Field(pattern="^(file|folder)$")


class ChromeRequest(BaseModel):
    target: str = Field(default="", max_length=500)

def validate_open_path(path_text, kind, roots):
    """Allow opening only permitted files and folders inside configured roots."""

    try:
        requested = Path(
            os.path.expandvars(path_text.strip().strip('"'))
        ).expanduser()

        candidate = requested.resolve(strict=True)

        if kind == "folder" and not candidate.is_dir():
            return None, "The selected path is not a folder."

        if kind == "file" and not candidate.is_file():
            return None, "The selected path is not a file."

        if kind == "file" and _is_sensitive(candidate):
            return None, "Opening this sensitive file is blocked."

        allowed = False

        for root_text in roots:
            try:
                root = Path(
                    os.path.expandvars(str(root_text))
                ).expanduser().resolve(strict=True)

                if candidate.is_relative_to(root):
                    allowed = True
                    break

            except (OSError, ValueError, RuntimeError):
                continue

        if not allowed:
            return None, (
                "This path is outside IRIS's configured search locations."
            )

        # Reject a selected item that is itself a junction or symbolic link.
        if _is_reparse_point(requested):
            return None, "Opening a junction or symbolic link is blocked."

        return candidate, None

    except (OSError, ValueError, RuntimeError):
        return None, "IRIS could not validate this path."
def execute_scout(request: Request, operation: str, query: str):
    scout = request.app.state.scout

    operations = {
        "research": scout.research_topic,
        "search": scout.search_internet,
        "programming": scout.research_programming,
    }

    try:
        result = operations[operation](query)

        return {
            "ok": True,
            "agent": "scout",
            "operation": operation,
            "query": query,
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    except Exception:
        logger.exception("Scout operation failed: %s", operation)

        raise HTTPException(
            status_code=500,
            detail="Scout could not complete the request. Check the IRIS API console.",
        )


@app.get("/api/health")
def health_check():
    return {
        "ok": True,
        "application": "IRIS",
        "agent": "Scout",
        "status": "online",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

@app.post("/api/conversation")
async def conversation_chat(request: Request, payload: ConversationRequest):
    """Generate a conversational response using IRIS's hosted AI provider."""

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Conversation requests must come from the IRIS dashboard.",
        )

    try:
        history = [
            {"role": item.role, "content": item.content}
            for item in payload.history[-12:]
        ]

        answer = await request.app.state.conversation.respond(
            payload.message,
            history,
        )

        return {
            "ok": True,
            "agent": "IRIS",
            "response": answer,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    except OpenRouterError as error:
        logger.warning("IRIS conversation provider error: %s", error)
        raise HTTPException(status_code=502, detail=str(error))

    except Exception:
        logger.exception("IRIS conversation request failed.")
        raise HTTPException(
            status_code=500,
            detail="IRIS could not generate a response. Check the backend console.",
        )


@app.get("/api/voice/status")
def voice_status(request: Request):
    return request.app.state.voice.get_status()

@app.get("/api/voice/events")
def voice_events(request: Request):
    """Deliver recognized voice commands to the IRIS dashboard."""

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Voice events must be requested from the IRIS dashboard.",
        )

    event = request.app.state.voice.get_next_event()

    return {
        "ok": True,
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/voice/listen/start")
def voice_listen_start(request: Request):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Listening requests must come from the IRIS dashboard.",
        )

    try:
        return request.app.state.voice.start_listening()
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error))


@app.post("/api/voice/listen/stop")
def voice_listen_stop(request: Request):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Listening requests must come from the IRIS dashboard.",
        )

    try:
        return request.app.state.voice.stop_listening()
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error))

@app.post("/api/voice/speak")
def voice_speak(request: Request, payload: SpeakRequest):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Speech requests must come from the IRIS dashboard.",
        )

    try:
        audio = request.app.state.voice.speak(payload.text)

        return StreamingResponse(
            BytesIO(audio),
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": 'inline; filename="iris-speech.mp3"',
                "Cache-Control": "no-store",
            },
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )


@app.post("/api/scout/research")
def research(request: Request, payload: ScoutRequest):
    return execute_scout(request, "research", payload.query)


@app.post("/api/scout/search")
def search(request: Request, payload: ScoutRequest):
    return execute_scout(request, "search", payload.query)


@app.post("/api/scout/programming")
def programming_research(request: Request, payload: ScoutRequest):
    return execute_scout(request, "programming", payload.query)


@app.post("/api/scout/folders")
def folders(request: Request, payload: FolderListRequest):
    try:
        result = request.app.state.scout.list_folders(
            limit=payload.limit
        )

        return {
            "ok": True,
            "agent": "scout",
            "operation": "local_folders",
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    except Exception:
        logger.exception("Local folder discovery failed.")

        raise HTTPException(
            status_code=500,
            detail="Scout could not list local folders. Check the IRIS API console.",
        )
@app.post("/api/scout/local-search")
def local_search(request: Request, payload: LocalSearchRequest):
    scout = request.app.state.scout

    try:
        query = payload.query.strip()

        if ":" not in query:
            raise HTTPException(
                status_code=400,
                detail="Use folder: or file: to specify a local search.",
            )

        search_type, search_query = query.split(":", 1)
        search_type = search_type.casefold().strip()
        search_query = search_query.strip()

        if not search_query:
            raise HTTPException(
                status_code=400,
                detail="Please provide a file or folder name.",
            )

        if search_type == "folder":
            operation = "local_folder_search"
            paths = scout.find_folder_matches(search_query)

            kind = "folder"

        elif search_type == "file":
            operation = "local_files"
            paths = scout.find_file_matches(search_query)

            kind = "file"

        else:
            raise HTTPException(
                status_code=400,
                detail="Search type must be file: or folder:.",
            )

        matches = [
            {
                "name": path.name,
                "path": str(path),
                "kind": kind,
            }
            for path in paths
        ]

        if matches:
            result = (
                f"SCOUT: Found {len(matches)} matching "
                f"{kind}{'s' if len(matches) != 1 else ''} "
                f"matching '{search_query}'."
            )
        else:
            result = (
                f"SCOUT: No {kind}s found matching '{search_query}'."
            )

        return {
            "ok": True,
            "agent": "scout",
            "operation": operation,
            "query": search_query,
            "result": result,
            "matches": matches,
            "count": len(matches),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Local search failed.")

        raise HTTPException(
            status_code=500,
            detail="Scout could not complete the local search. Check the IRIS API console.",
        )
@app.post("/api/operator/open")
def operator_open(request: Request, payload: OpenPathRequest):
    """Open a user-selected search result in Windows."""

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="This action must be requested from the IRIS dashboard.",
        )

    config = load_config()

    path, error = validate_open_path(
        payload.path,
        payload.kind,
        config.get("search_roots", []),
    )

    if error:
        raise HTTPException(status_code=403, detail=error)

    ok, message = open_path(str(path))

    if not ok:
        raise HTTPException(status_code=500, detail=message)

    return {
        "ok": True,
        "agent": "operator",
        "operation": "open_path",
        "path": str(path),
        "kind": payload.kind,
        "result": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/operator/chrome")
def operator_chrome(request: Request, payload: ChromeRequest):
    """Launch Chrome at a website or search for a phrase."""

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="This action must be requested from the IRIS dashboard.",
        )

    target = payload.target.strip()

    if not target:
        ok, message = launch_chrome()
    else:
        lower_target = target.casefold()

        prefixes = (
            "and search for ",
            "and search ",
            "and go to ",
            "and navigate to ",
            "search for ",
            "search ",
            "go to ",
            "navigate to ",
        )

        for prefix in prefixes:
            if lower_target.startswith(prefix):
                target = target[len(prefix):].strip()
                break

        if not target:
            raise HTTPException(
                status_code=400,
                detail="Please specify a website or search query.",
            )

        if target.casefold().startswith(("https://", "http://")):
            url = target
        elif "." in target and " " not in target:
            url = "https://" + target
        else:
            url = (
                "https://www.google.com/search?"
                + urlencode({"q": target})
            )

        ok, message = launch_chrome(url)

    if not ok:
        raise HTTPException(status_code=500, detail=message)

    return {
        "ok": True,
        "agent": "operator",
        "operation": "launch_chrome",
        "result": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
def HTTPExceptionResponseForbidden():
    from starlette.responses import JSONResponse

    return JSONResponse(
        status_code=403,
        content={
            "detail": "Requests from this origin are not allowed."
        },
    )
# Serve the production React dashboard.
# This must remain after all API route definitions.
if FRONTEND_DIST.is_dir():
    app.mount(
        "/",
        StaticFiles(
            directory=str(FRONTEND_DIST),
            html=True,
        ),
        name="iris_dashboard",
    )

    logger.info("IRIS production dashboard mounted.")
else:
    logger.warning("IRIS production dashboard was not found.")