from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlparse
import logging
import os
import asyncio
import re
import shutil
import subprocess
import tempfile
import mss

from fastapi import (
    FastAPI,
    HTTPException,
    Request,
    UploadFile,
    File,
    Form,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from typing import Any, Literal

from .operator_permissions import (
    create_confirmation,
    evaluate_action,
)
from .conversation import (
    ConversationEngine,
    ConversationStore,
    OpenRouterError,
)
from io import BytesIO
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from .voice import VoiceService
from .config import load_config
from .memory import Memory
from .agents.scout.scout import Scout
from .file_tools import (
    open_path,
    _is_sensitive,
    _is_reparse_point,
)
from .windows_tools import (
    launch_chrome,
    launch_registered_application,
    close_registered_application,
)
from .application_registry import (
    discover_applications,
    search_applications,
)
from .system_controls import (
    get_volume,
    set_volume,
    adjust_volume,
    get_brightness,
    set_brightness,
    adjust_brightness,
    mute_volume,
    unmute_volume,
)
from .screen_intelligence.vision_provider import (
    VisionProvider,
    VisionProviderError,
)
from .screen_intelligence.image_input import (
    ImageInputError,
    MAX_UPLOAD_BYTES,
    validate_image,
)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("iris.api")

# Read-only Windows application discovery cache.
APPLICATION_CATALOGUE_CACHE = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST = PROJECT_ROOT / "iris-desktop-ui" / "dist"

ALLOWED_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.scout = Scout(load_config())
    app.state.voice = VoiceService()
    app.state.vision = VisionProvider()

    # Initialize persistent memory before the conversation engine.
    app.state.memory = Memory()

    # Inject the shared memory instance.
    app.state.conversation = ConversationEngine(
        memory=app.state.memory,
    )
    app.state.conversations = ConversationStore()
    app.state.conversation_locks = {}

    logger.info("IRIS Scout API initialized.")
    logger.info("IRIS Voice API initialized.")
    logger.info("IRIS Conversation API initialized.")
    logger.info("IRIS Memory API initialized.")
    logger.info("IRIS Persistent Conversation Store initialized.")
    logger.info("IRIS Screen Intelligence API initialized.")

    try:
        yield

    finally:
        try:
            await app.state.conversation.close()
            logger.info("IRIS conversation client closed.")

        finally:
            try:
                await app.state.vision.close()
                logger.info("IRIS vision client closed.")

            finally:
                try:
                    app.state.voice.close()

                finally:
                    app.state.memory.close()
                    logger.info("IRIS API shut down.")


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ConversationRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[ConversationMessage] = Field(default_factory=list)


class ConversationCreateRequest(BaseModel):
    title: str = Field(
        default="New conversation",
        min_length=1,
        max_length=120,
    )


class ConversationRenameRequest(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=120,
    )


class PersistentMessageRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=4000,
    )


class MemoryCreateRequest(BaseModel):
    category: Literal[
        "profile",
        "project",
        "application",
        "preference",
        "knowledge",
        "workflow",
    ]

    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=5000)

    source: Literal["explicit", "confirmed"] = "explicit"


class MemoryUpdateRequest(BaseModel):
    category: Literal[
        "profile",
        "project",
        "application",
        "preference",
        "knowledge",
        "workflow",
    ] | None = None

    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=5000)

    source: Literal["explicit", "confirmed"] | None = None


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
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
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


# ============================================================
# IRIS MEMORY API
# ============================================================


def _require_memory_dashboard_origin(request: Request):
    """
    Restrict memory API access to approved IRIS dashboard origins.

    This is a browser-origin check, not a substitute for
    authentication against arbitrary local processes.
    """

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Memory requests must come from the IRIS dashboard.",
        )


@app.get("/api/memory")
def list_memories(
    request: Request,
    category: Literal[
        "profile",
        "project",
        "application",
        "preference",
        "knowledge",
        "workflow",
    ] | None = None,
    include_archived: bool = False,
    limit: int = 50,
):
    _require_memory_dashboard_origin(request)

    if not 1 <= limit <= 100:
        raise HTTPException(
            status_code=400,
            detail="Memory limit must be between 1 and 100.",
        )

    try:
        memories = request.app.state.memory.search_memories(
            category=category,
            include_archived=include_archived,
            limit=limit,
        )

        return {
            "ok": True,
            "count": len(memories),
            "memories": memories,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/memory/search")
def search_memories(
    request: Request,
    q: str,
    category: Literal[
        "profile",
        "project",
        "application",
        "preference",
        "knowledge",
        "workflow",
    ] | None = None,
    include_archived: bool = False,
    limit: int = 50,
):
    _require_memory_dashboard_origin(request)

    query = q.strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="A search query is required.",
        )

    if not 1 <= limit <= 100:
        raise HTTPException(
            status_code=400,
            detail="Memory limit must be between 1 and 100.",
        )

    try:
        memories = request.app.state.memory.search_memories(
            query=query,
            category=category,
            include_archived=include_archived,
            limit=limit,
        )

        return {
            "ok": True,
            "query": query,
            "count": len(memories),
            "memories": memories,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/memory")
def create_memory(
    request: Request,
    payload: MemoryCreateRequest,
):
    _require_memory_dashboard_origin(request)

    try:
        memory = request.app.state.memory.save_memory(
            **payload.dict()
        )

        return {
            "ok": True,
            "message": "Memory saved successfully.",
            "memory": memory,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.patch("/api/memory/{memory_id}")
def update_memory(
    request: Request,
    memory_id: int,
    payload: MemoryUpdateRequest,
):
    _require_memory_dashboard_origin(request)

    if memory_id < 1:
        raise HTTPException(
            status_code=400,
            detail="Invalid memory ID.",
        )

    updates = payload.dict(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No memory changes were provided.",
        )

    try:
        memory = request.app.state.memory.update_memory(
            memory_id,
            **updates,
        )

        if memory is None:
            raise HTTPException(
                status_code=404,
                detail="Memory not found or already archived.",
            )

        return {
            "ok": True,
            "message": "Memory updated successfully.",
            "memory": memory,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.delete("/api/memory/{memory_id}")
def archive_memory(
    request: Request,
    memory_id: int,
):
    _require_memory_dashboard_origin(request)

    if memory_id < 1:
        raise HTTPException(
            status_code=400,
            detail="Invalid memory ID.",
        )

    archived = request.app.state.memory.archive_memory(memory_id)

    if not archived:
        raise HTTPException(
            status_code=404,
            detail="Memory not found or already archived.",
        )

    return {
        "ok": True,
        "message": "Memory archived successfully.",
        "memory_id": memory_id,
    }


# ============================================================
# END IRIS MEMORY API
# ============================================================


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


class GitCloneRequest(BaseModel):
    repository_url: str = Field(min_length=1, max_length=500)
    destination_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )


class OperatorConfirmationRequest(BaseModel):
    action: str = Field(min_length=1, max_length=100)
    arguments: dict[str, Any] = Field(default_factory=dict)


class ApplicationLaunchRequest(BaseModel):
    app_name: str = Field(min_length=1, max_length=120)


class ApplicationCloseRequest(BaseModel):
    app_name: str = Field(min_length=1, max_length=120)


class SystemControlRequest(BaseModel):
    mode: Literal["set", "adjust", "mute", "unmute"]
    value: int = Field(default=0, ge=-100, le=100)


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


# ============================================================
# APPLICATION DISCOVERY API
# ============================================================


def get_application_catalogue():
    """
    Return the cached application catalogue.

    Discovery reads Windows registry entries and Start Menu
    shortcuts. It never launches or modifies applications.
    """
    global APPLICATION_CATALOGUE_CACHE

    if APPLICATION_CATALOGUE_CACHE is None:
        logger.info("Building IRIS application catalogue.")

        APPLICATION_CATALOGUE_CACHE = discover_applications()

        logger.info(
            "IRIS discovered %s applications.",
            APPLICATION_CATALOGUE_CACHE["count"],
        )

    return APPLICATION_CATALOGUE_CACHE


@app.get("/api/applications")
def list_applications():
    """Return all discovered applications."""

    catalogue = get_application_catalogue()

    return {
        "ok": True,
        "agent": "operator",
        "operation": "application_discovery",
        "count": catalogue["count"],
        "registry_count": catalogue["registry_count"],
        "shortcut_count": catalogue["shortcut_count"],
        "applications": catalogue["applications"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/applications/search")
def application_search(q: str = ""):
    """Search the cached application catalogue."""

    query = q.strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="Please provide an application search query.",
        )

    if len(query) > 120:
        raise HTTPException(
            status_code=400,
            detail="Application search query is too long.",
        )

    catalogue = get_application_catalogue()

    matches = search_applications(
        query,
        catalogue["applications"],
    )

    return {
        "ok": True,
        "agent": "operator",
        "operation": "application_search",
        "query": query,
        "count": len(matches),
        "applications": matches,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _normalise_application_query(value):
    """Normalize application names and common spoken aliases."""
    import re

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value or "").casefold(),
    )


APPLICATION_ALIASES = {
    "brave": "brave",
    "spotify": "spotify",
    "gitbash": "gitbash",
    "bash": "gitbash",
    "vscode": "visualstudiocode",
    "vscodeeditor": "visualstudiocode",
    "visualstudiocode": "visualstudiocode",
    "whatsapp": "whatsapp",
    "githubcopilot": "githubcopilot",
}


def _find_application_matches(query, applications):
    """Resolve a safe alias to one exact catalogue application."""
    requested = _normalise_application_query(query)

    if not requested:
        return []

    canonical = APPLICATION_ALIASES.get(requested, requested)

    matches = []

    for application in applications:
        actual = _normalise_application_query(application.get("name", ""))

        actual_canonical = APPLICATION_ALIASES.get(actual, actual)

        if actual == requested or actual_canonical == canonical:
            matches.append(application)

    return matches


@app.post("/api/operator/launch")
def operator_launch_application(
    request: Request,
    payload: ApplicationLaunchRequest,
):
    """
    Launch an application by its exact discovered catalogue name.

    This endpoint does not accept executable paths or command arguments.
    """

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Application launches must originate from the IRIS dashboard.",
        )

    permission = evaluate_action("application.launch")

    if permission["decision"] != "allow":
        raise HTTPException(
            status_code=403,
            detail=permission["reason"],
        )

    requested_name = payload.app_name.strip()

    if not requested_name:
        raise HTTPException(
            status_code=400,
            detail="Please provide an application name.",
        )

    catalogue = get_application_catalogue()

    matches = _find_application_matches(
        requested_name,
        catalogue["applications"],
    )

    if not matches:
        raise HTTPException(
            status_code=404,
            detail="That exact application name was not found in the IRIS catalogue.",
        )

    if len(matches) != 1:
        raise HTTPException(
            status_code=409,
            detail="Multiple catalogue entries match this application name. Launch was refused.",
        )

    application = matches[0]

    if not application.get("launchable"):
        raise HTTPException(
            status_code=403,
            detail="IRIS has not approved this application for launching.",
        )

    success, message = launch_registered_application(application)

    if not success:
        logger.warning(
            "IRIS application launch rejected for %s: %s",
            application["name"],
            message,
        )

        raise HTTPException(
            status_code=400,
            detail=message,
        )

    logger.info(
        "IRIS launched application: %s",
        application["name"],
    )

    return {
        "ok": True,
        "agent": "operator",
        "operation": "application_launch",
        "application": application["name"],
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _validate_system_control_request(request):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="System controls must originate from the IRIS dashboard.",
        )


@app.post("/api/operator/close")
def operator_close_application(
    request: Request,
    payload: ApplicationCloseRequest,
):
    """
    Gracefully close an application by its exact catalogue name.

    Does not accept process IDs, executable paths, or shell commands.
    """

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Application closing must originate from the IRIS dashboard.",
        )

    permission = evaluate_action("application.close")

    if permission["decision"] != "allow":
        raise HTTPException(
            status_code=403,
            detail=permission["reason"],
        )

    requested_name = payload.app_name.strip()

    if not requested_name:
        raise HTTPException(
            status_code=400,
            detail="Please provide an application name.",
        )

    catalogue = get_application_catalogue()

    matches = _find_application_matches(
        requested_name,
        catalogue["applications"],
    )

    # Settings is included explicitly because Windows can expose
    # its application identity through the Start Apps catalogue.
    if not matches:
        raise HTTPException(
            status_code=404,
            detail="That exact application name was not found in the IRIS catalogue.",
        )

    if len(matches) != 1:
        raise HTTPException(
            status_code=409,
            detail="Multiple catalogue entries match. Closing was refused.",
        )

    application = matches[0]

    success, message = close_registered_application(application)

    if not success:
        logger.warning(
            "IRIS application close refused for %s: %s",
            application["name"],
            message,
        )

        raise HTTPException(
            status_code=409,
            detail=message,
        )

    logger.info(
        "IRIS requested graceful closure of %s.",
        application["name"],
    )

    return {
        "ok": True,
        "agent": "operator",
        "operation": "application_close",
        "application": application["name"],
        "message": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/operator/volume")
def operator_control_volume(
    request: Request,
    payload: SystemControlRequest,
):
    _validate_system_control_request(request)

    permission = evaluate_action("system.volume.set")

    if permission["decision"] != "allow":
        raise HTTPException(
            status_code=403,
            detail=permission["reason"],
        )

    muted = False

    if payload.mode == "mute":
        result = mute_volume()
        actual = result["level"]
        muted = result["muted"]

    elif payload.mode == "unmute":
        result = unmute_volume()
        actual = result["level"]
        muted = result["muted"]

    elif payload.mode == "set":
        if not 0 <= payload.value <= 100:
            raise HTTPException(
                status_code=400,
                detail="Volume must be between 0 and 100.",
            )

        actual = set_volume(payload.value)

    else:
        actual = adjust_volume(payload.value)

    logger.info(
        "IRIS volume operation %s completed: %s%%, muted=%s",
        payload.mode,
        actual,
        muted,
    )

    return {
        "ok": True,
        "agent": "operator",
        "operation": payload.mode,
        "level": actual,
        "muted": muted,
        "message": (
            "System volume muted."
            if muted
            else f"System volume is now {actual}%."
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/operator/brightness")
def operator_control_brightness(
    request: Request,
    payload: SystemControlRequest,
):
    _validate_system_control_request(request)

    permission = evaluate_action("system.brightness.set")

    if permission["decision"] != "allow":
        raise HTTPException(
            status_code=403,
            detail=permission["reason"],
        )

    if payload.mode == "set":
        if not 0 <= payload.value <= 100:
            raise HTTPException(
                status_code=400,
                detail="Brightness must be between 0 and 100.",
            )

        actual = set_brightness(payload.value)

    else:
        actual = adjust_brightness(payload.value)

    logger.info("IRIS set display brightness to %s%%", actual)

    return {
        "ok": True,
        "agent": "operator",
        "operation": "brightness",
        "level": actual,
        "message": f"Display brightness is now {actual}%.",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/applications/refresh")
def refresh_applications(request: Request):
    """
    Rebuild the application catalogue.

    This refreshes discovery data only. It does not launch,
    install, update, uninstall, or modify applications.
    """
    global APPLICATION_CATALOGUE_CACHE

    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="This action must be requested from the IRIS dashboard.",
        )

    logger.info("Refreshing IRIS application catalogue.")

    try:
        refreshed_catalogue = discover_applications()

        APPLICATION_CATALOGUE_CACHE = refreshed_catalogue

        return {
            "ok": True,
            "agent": "operator",
            "operation": "application_refresh",
            "count": refreshed_catalogue["count"],
            "registry_count": refreshed_catalogue["registry_count"],
            "shortcut_count": refreshed_catalogue["shortcut_count"],
            "applications": refreshed_catalogue["applications"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    except Exception:
        logger.exception("Application catalogue refresh failed.")

        raise HTTPException(
            status_code=500,
            detail="IRIS could not refresh the application catalogue.",
        )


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

@app.post("/api/conversations")
def create_persistent_conversation(
    request: Request,
    payload: ConversationCreateRequest,
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Invalid dashboard origin.")

    try:
        conversation = request.app.state.conversations.create_conversation(
            title=payload.title.strip()
        )
        return {"ok": True, "conversation": conversation}

    except Exception:
        logger.exception("Could not create conversation.")
        raise HTTPException(status_code=500, detail="Could not create conversation.")


@app.get("/api/conversations")
def list_persistent_conversations(
    request: Request,
    include_archived: bool = False,
    limit: int = 100,
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Invalid dashboard origin.")

    if not 1 <= limit <= 200:
        raise HTTPException(status_code=400, detail="Limit must be between 1 and 200.")

    conversations = request.app.state.conversations.list_conversations(
        include_archived=include_archived,
        limit=limit,
    )
    return {"ok": True, "conversations": conversations}


@app.get("/api/conversations/search")
def search_persistent_conversations(
    request: Request,
    q: str,
    limit: int = 50,
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Invalid dashboard origin.")

    query = q.strip()

    if not query:
        raise HTTPException(status_code=400, detail="Search query cannot be empty.")

    if not 1 <= limit <= 100:
        raise HTTPException(status_code=400, detail="Limit must be between 1 and 100.")

    conversations = request.app.state.conversations.search_conversations(
        query,
        limit=limit,
    )
    return {"ok": True, "conversations": conversations}


@app.get("/api/conversations/{conversation_id}")
def get_persistent_conversation(
    request: Request,
    conversation_id: int,
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Invalid dashboard origin.")

    if conversation_id < 1:
        raise HTTPException(status_code=400, detail="Invalid conversation ID.")

    conversation = request.app.state.conversations.get_conversation(conversation_id)

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    return {"ok": True, "conversation": conversation}


@app.post("/api/conversations/{conversation_id}/messages")
async def send_persistent_message(
    request: Request,
    conversation_id: int,
    payload: PersistentMessageRequest,
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Invalid dashboard origin.")

    if conversation_id < 1:
        raise HTTPException(status_code=400, detail="Invalid conversation ID.")

    lock = request.app.state.conversation_locks.setdefault(
        conversation_id,
        asyncio.Lock(),
    )

    await lock.acquire()

    try:
        store = request.app.state.conversations
        conversation = store.get_conversation(conversation_id)

        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")

        if conversation.get("status") != "active":
            raise HTTPException(status_code=409, detail="This conversation is archived.")

        history = [
            {
                "role": message["role"],
                "content": message["content"],
            }
            for message in conversation.get("messages", [])[-8:]
            if message.get("role") in ("user", "assistant")
        ]

        response = await request.app.state.conversation.respond(
            payload.message,
            history=history,
        )

        saved_messages = store.add_exchange(
            conversation_id,
            payload.message,
            response,
        )

        return {
            "ok": True,
            "response": response,
            "conversation_id": conversation_id,
            "messages": saved_messages,
        }

    except HTTPException:
        raise

    except OpenRouterError:
        logger.exception("Persistent conversation provider failed.")
        raise HTTPException(
            status_code=502,
            detail="IRIS could not reach its AI provider.",
        )

    except Exception:
        logger.exception("Persistent conversation message failed.")
        raise HTTPException(
            status_code=500,
            detail="IRIS could not save or generate this message.",
        )

    finally:
        lock.release()


@app.patch("/api/conversations/{conversation_id}")
def rename_persistent_conversation(
    request: Request,
    conversation_id: int,
    payload: ConversationRenameRequest,
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Invalid dashboard origin.")

    if conversation_id < 1:
        raise HTTPException(status_code=400, detail="Invalid conversation ID.")

    store = request.app.state.conversations
    conversation = store.rename_conversation(
        conversation_id,
        payload.title.strip(),
    )

    if conversation is None:
        existing = store.get_conversation(conversation_id)

        if existing is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")

        raise HTTPException(status_code=409, detail="This conversation cannot be renamed.")

    return {"ok": True, "conversation": conversation}


@app.delete("/api/conversations/{conversation_id}")
def archive_persistent_conversation(
    request: Request,
    conversation_id: int,
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Invalid dashboard origin.")

    if conversation_id < 1:
        raise HTTPException(status_code=400, detail="Invalid conversation ID.")

    archived = request.app.state.conversations.archive_conversation(conversation_id)

    if not archived:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    return {
        "ok": True,
        "conversation_id": conversation_id,
        "status": "archived",
    }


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


@app.post("/api/screen/analyze")
async def analyze_screen_image(
    request: Request,
    image: UploadFile = File(...),
    instruction: str = Form(
        default="Analyze this screenshot and help me understand and solve the problem."
    ),
    cloud_consent: bool = Form(...),
    conversation_id: int | None = Form(default=None),
):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Screen analysis requests must come from the IRIS dashboard.",
        )

    if not cloud_consent:
        raise HTTPException(
            status_code=400,
            detail="Explicit cloud-analysis consent is required.",
        )

    validated = None
    conversation_lock = None

    try:
        if not instruction.strip() or len(instruction) > 4000:
            raise HTTPException(
                status_code=400,
                detail="Instructions must contain between 1 and 4000 characters.",
            )

        # Validate and lock the conversation BEFORE external analysis.
        store = request.app.state.conversations

        if conversation_id is not None:
            if conversation_id < 1:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid conversation ID.",
                )

            locks = request.app.state.conversation_locks

            conversation_lock = locks.setdefault(
                conversation_id,
                asyncio.Lock(),
            )

            await conversation_lock.acquire()

            conversation = store.get_conversation(conversation_id)

            if conversation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found.",
                )

            if conversation["status"] != "active":
                raise HTTPException(
                    status_code=409,
                    detail="This conversation is archived.",
                )

        # Read and validate the uploaded image.
        image_bytes = await image.read(MAX_UPLOAD_BYTES + 1)

        if len(image_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Image exceeds the 10 MB upload limit.",
            )

        try:
            validated = validate_image(image_bytes)

        except ImageInputError:
            raise HTTPException(
                status_code=400,
                detail="Invalid or unsupported image. Use PNG or JPEG under 10 MB.",
            )

        # External analysis happens only after consent and validation.
        analysis = await request.app.state.vision.analyze(
            validated,
            instruction=instruction.strip(),
        )

        saved_exchange = None

        if conversation_id is not None:
            try:
                saved_exchange = store.add_exchange(
                    conversation_id,
                    instruction.strip(),
                    analysis,
                )

            except ValueError as error:
                raise HTTPException(
                    status_code=400,
                    detail=str(error),
                )

        return {
            "ok": True,
            "model": request.app.state.vision.model,
            "analysis": analysis,
            "image": {
                "width": validated.width,
                "height": validated.height,
                "format": validated.original_format,
            },
            "conversation_id": conversation_id,
            "messages": saved_exchange,
        }

    except VisionProviderError:
        logger.exception("IRIS screen image analysis provider failed.")
        raise HTTPException(
            status_code=502,
            detail="Image analysis provider failed. Check configuration or try again.",
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception("Unexpected IRIS screen image analysis failure.")
        raise HTTPException(
            status_code=500,
            detail="IRIS could not complete screen image analysis.",
        )

    finally:
        if conversation_lock is not None and conversation_lock.locked():
            conversation_lock.release()

        if validated is not None:
            validated.image.close()

        await image.close()

@app.post("/api/screen/capture")
def capture_screen(request: Request):
    if request.headers.get("origin") not in ALLOWED_ORIGINS:
        raise HTTPException(
            status_code=403,
            detail="Screen capture requests must come from the IRIS dashboard.",
        )

    try:
        with mss.mss() as screen:
            monitor = screen.monitors[0]
            screenshot = screen.grab(monitor)

            image_bytes = mss.tools.to_png(
                screenshot.rgb,
                screenshot.size,
            )

        if len(image_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Captured screenshot exceeds the 10 MB limit.",
            )

        validated = validate_image(image_bytes)

        try:
            return StreamingResponse(
                BytesIO(image_bytes),
                media_type="image/png",
                headers={
                    "Content-Disposition": 'inline; filename="iris-screen.png"',
                    "Cache-Control": "no-store",
                },
            )
        finally:
            validated.image.close()

    except HTTPException:
        raise

    except Exception:
        logger.exception("IRIS desktop screen capture failed.")
        raise HTTPException(
            status_code=500,
            detail="IRIS could not capture the desktop screen.",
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
            result = f"SCOUT: No {kind}s found matching '{search_query}'."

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
            detail="Scout could not complete the local search. Check the IRIS")