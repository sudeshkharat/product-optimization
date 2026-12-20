import asyncio
import csv
import io
import json
import logging
import re
import traceback

log = logging.getLogger(__name__)
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List

import os
from fastapi import FastAPI, HTTPException, Request, Depends, Header, Query, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from .models import OptimizeRequest, JobResponse
from .pipeline import (startup_resources, run_stage1, run_stage2,
                        search_competitor_listings,
                        get_pipeline_trace, verify_optimization)
from .chatbot import stream_chat
from .database import (
    init_db, seed_admin,
    create_user, get_user_by_email,
    get_daily_usage, increment_usage,
)
from .auth import (
    hash_password, verify_password, create_token,
    get_current_user, get_current_user_sse, require_usage_quota,
    DAILY_LIMIT,
)
from .config import ADMIN_EMAIL, ADMIN_PASSWORD

# ── Rate limiter ──────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(title="eBay Optimizer API", version="3.0.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

ALLOWED_ORIGINS = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://localhost:3000"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── In-memory stores ──────────────────────────────────────────────────────────
_stage1_queues: Dict[str, asyncio.Queue] = {}
_stage1_states: Dict[str, dict]          = {}
_stage2_queues: Dict[str, asyncio.Queue] = {}
_executor = ThreadPoolExecutor(max_workers=4)


_resources_ready = False
_startup_error: str = ""

async def _load_resources_bg():
    global _resources_ready, _startup_error
    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(_executor, startup_resources)
        _resources_ready = True
        log.info("Startup resources loaded successfully.")
    except Exception as exc:
        _startup_error = str(exc)
        log.error("Startup resources failed: %s\n%s", exc, traceback.format_exc())


@app.on_event("startup")
async def on_startup():
    # Init SQLite schema + admin — fast, blocking is fine
    init_db()
    if ADMIN_PASSWORD:
        seed_admin(ADMIN_EMAIL, hash_password(ADMIN_PASSWORD))
    # Load ML resources in background so server accepts connections immediately
    asyncio.create_task(_load_resources_bg())


# ══════════════════════════════════════════════════════════════════════════════
# AUTH  — Signup / Login / Me
# ══════════════════════════════════════════════════════════════════════════════

class SignupRequest(BaseModel):
    email:    str
    password: str


class LoginRequest(BaseModel):
    email:    str
    password: str


def _validate_password(password: str):
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")


def _user_response(user: dict, token: str) -> dict:
    uses_today = get_daily_usage(user["id"])
    return {
        "token":       token,
        "email":       user["email"],
        "is_admin":    bool(user.get("is_admin")),
        "uses_today":  uses_today,
        "daily_limit": None if user.get("is_admin") else DAILY_LIMIT,
    }


@app.post("/auth/signup")
@limiter.limit("5/minute")
async def signup(request: Request, body: SignupRequest):
    try:
        return await _do_signup(body)
    except HTTPException:
        raise
    except Exception as exc:
        log.error("Signup error: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Signup failed: {exc}")


async def _do_signup(body: SignupRequest):
    email = body.email.lower().strip()

    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(status_code=400, detail="Invalid email address.")
    _validate_password(body.password)

    if get_user_by_email(email):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user  = create_user(email, hash_password(body.password))
    token = create_token(user["id"])
    return _user_response(user, token)


@app.post("/auth/login")
@limiter.limit("10/minute")
async def login(request: Request, body: LoginRequest):
    try:
        user = get_user_by_email(body.email)
        if not user or not verify_password(body.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Incorrect email or password.")
    except HTTPException:
        raise
    except Exception as exc:
        log.error("Login error: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Login failed: {exc}")

    token = create_token(user["id"])
    return _user_response(user, token)


@app.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    uses_today = get_daily_usage(user["id"])
    return {
        "email":       user["email"],
        "is_admin":    bool(user.get("is_admin")),
        "uses_today":  uses_today,
        "daily_limit": None if user.get("is_admin") else DAILY_LIMIT,
    }


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 1  — Extract + Score
# ══════════════════════════════════════════════════════════════════════════════

PIPELINE_VERSION = "2026-07-12-quota-rank-fix"

@app.get("/api/health")
async def health():
    return {"status": "ok", "resources_ready": _resources_ready,
            "startup_error": _startup_error or None,
            "pipeline_version": PIPELINE_VERSION}


@app.post("/api/optimize", response_model=JobResponse)
@limiter.limit("10/minute")
async def start_stage1(request: Request, body: OptimizeRequest,
                       user: dict = Depends(require_usage_quota)):
    if not _resources_ready:
        raise HTTPException(status_code=503, detail="Server is still loading AI models. Please wait 30–60 seconds and try again.")
    if not body.url.strip():
        raise HTTPException(status_code=400, detail="URL is required.")

    job_id = str(uuid.uuid4())
    queue  = asyncio.Queue()
    _stage1_queues[job_id] = queue
    loop = asyncio.get_event_loop()

    def push(event: dict):
        asyncio.run_coroutine_threadsafe(queue.put(event), loop)

    def run():
        try:
            state = run_stage1(body.url, push)
            _stage1_states[job_id] = state
        except Exception as exc:
            push({"type": "error", "message": str(exc)})

    # Increment usage (admin: still tracked but limit not enforced)
    if not user.get("is_admin"):
        increment_usage(user["id"])

    loop.run_in_executor(_executor, run)
    return {"job_id": job_id}


@app.get("/api/optimize/{job_id}/stream")
async def stream_stage1(job_id: str, user: dict = Depends(get_current_user_sse)):
    """SSE — token accepted via ?token= query param (EventSource limitation)."""
    queue = _stage1_queues.get(job_id)
    if not queue:
        raise HTTPException(status_code=404, detail="Job not found.")

    async def generator():
        try:
            while True:
                event = await asyncio.wait_for(queue.get(), timeout=120)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") in ("scored", "error"):
                    break
        except asyncio.TimeoutError:
            yield f"data: {json.dumps({'type': 'error', 'message': 'Pipeline timed out.'})}\n\n"
        finally:
            _stage1_queues.pop(job_id, None)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 2  — Optimize
# ══════════════════════════════════════════════════════════════════════════════

class RunRequest(BaseModel):
    selection: str


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []


@app.post("/api/optimize/{job_id}/run", response_model=JobResponse)
async def start_stage2(job_id: str, request: RunRequest,
                       user: dict = Depends(get_current_user)):
    state = _stage1_states.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Stage 1 state not found.")

    valid = {"specs", "title", "description", "full"}
    if request.selection not in valid:
        raise HTTPException(status_code=400, detail=f"selection must be one of {valid}")

    queue = asyncio.Queue()
    _stage2_queues[job_id] = queue
    loop = asyncio.get_event_loop()

    def push(event: dict):
        asyncio.run_coroutine_threadsafe(queue.put(event), loop)

    def run():
        try:
            run_stage2(state, request.selection, push)
            _stage1_states[job_id] = state
        except Exception as exc:
            push({"type": "error", "message": str(exc)})

    loop.run_in_executor(_executor, run)
    return {"job_id": job_id}


@app.get("/api/optimize/{job_id}/run/stream")
async def stream_stage2(job_id: str, user: dict = Depends(get_current_user_sse)):
    """SSE — token accepted via ?token= query param."""
    queue = _stage2_queues.get(job_id)
    if not queue:
        raise HTTPException(status_code=404, detail="Stage 2 job not found.")

    async def generator():
        try:
            while True:
                event = await asyncio.wait_for(queue.get(), timeout=180)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") in ("result", "error"):
                    break
        except asyncio.TimeoutError:
            yield f"data: {json.dumps({'type': 'error', 'message': 'Optimization timed out.'})}\n\n"
        finally:
            _stage2_queues.pop(job_id, None)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


# ══════════════════════════════════════════════════════════════════════════════
# COMPETITOR BENCHMARK
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/optimize/{job_id}/benchmark")
async def get_benchmark(job_id: str, user: dict = Depends(get_current_user)):
    state = _stage1_states.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Job not found.")

    search_query = state["llm_output"].get("search_query", "")
    my_title     = state["o_dict"].get("title") or state["main_dict"].get("title", "")

    if not search_query:
        raise HTTPException(status_code=400, detail="No search query available.")

    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(
            _executor,
            lambda: search_competitor_listings(search_query, my_title),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Competitor search failed: {exc}")

    return result


# ══════════════════════════════════════════════════════════════════════════════
# EXPORT  — Before/After CSV
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/optimize/{job_id}/export")
async def export_listing(job_id: str, user: dict = Depends(get_current_user)):
    state = _stage1_states.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Job not found.")

    main_dict    = state["main_dict"]
    o_dict       = state["o_dict"]
    score_before = state["score_before"]

    orig_specs = main_dict.get("item_specs", {}) or {}
    opt_specs  = o_dict.get("item_specs",   {}) or {}
    item_id    = main_dict.get("item_id", "") or ""

    # Collect all spec field names (sorted for consistency)
    spec_keys = sorted(set(orig_specs.keys()) | set(opt_specs.keys()))

    # Fixed columns + one column per spec field
    fixed_cols = ["Action", "ItemID", "Title", "Description", "Category"]
    header     = fixed_cols + spec_keys

    orig_cat = main_dict.get("categories", "")
    if isinstance(orig_cat, list):
        orig_cat = " > ".join(str(c) for c in orig_cat)
    opt_cat  = o_dict.get("categories", orig_cat)
    if isinstance(opt_cat, list):
        opt_cat = " > ".join(str(c) for c in opt_cat)

    orig_row = (
        ["Delete", item_id,
         main_dict.get("title", ""),
         main_dict.get("description", ""),
         orig_cat]
        + [orig_specs.get(k, "") for k in spec_keys]
    )
    opt_row  = (
        ["Revise", item_id,
         o_dict.get("title", main_dict.get("title", "")),
         o_dict.get("description", main_dict.get("description", "")),
         opt_cat]
        + [opt_specs.get(k, orig_specs.get(k, "")) for k in spec_keys]
    )

    buf = io.StringIO()
    w   = csv.writer(buf)
    w.writerow(header)
    w.writerow(orig_row)
    w.writerow(opt_row)

    buf.seek(0)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=listing_{item_id or job_id[:8]}_optimized.csv"},
    )


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN — Pipeline trace & verification (admin only)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/optimize/{job_id}/trace")
async def admin_trace(job_id: str, user: dict = Depends(get_current_user)):
    """Return the full pipeline step trace for admin review."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required.")
    state = _stage1_states.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Job not found — session may have expired.")
    return get_pipeline_trace(state)


@app.post("/api/optimize/{job_id}/verify")
async def admin_verify(job_id: str, user: dict = Depends(get_current_user)):
    """Run Tavily-backed LLM verification of the optimized listing (admin only)."""
    if not user.get("is_admin"):
        raise HTTPException(status_code=403, detail="Admin access required.")
    state = _stage1_states.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Job not found — session may have expired.")
    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(_executor, lambda: verify_optimization(state))
    except Exception as exc:
        log.error("Verify error: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Verification failed: {exc}")
    return result


# ══════════════════════════════════════════════════════════════════════════════
# REVIEW — Dirt detection + right-value acceptance (eBay & Temu)
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/review/ebay/{job_id}")
async def review_ebay(job_id: str, user: dict = Depends(get_current_user)):
    """
    Run the eBay listing reviewer on an existing Stage-1 job.
    Finds junk data (tracking IDs, placeholder values, brand-in-MPN),
    semantically maps aspects, and returns clean metadata + markdown report.
    """
    state = _stage1_states.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="Job not found — run Stage 1 first.")

    from .review import review_ebay_listing
    from .pipeline import _build_llms

    main_dict = state["main_dict"]
    aspect_df = state.get("aspect_df")
    if aspect_df is None:
        raise HTTPException(status_code=400, detail="No aspect schema in job state.")

    # Flatten main_dict → flat_data (title + specs at one level, like the notebook)
    flat_data = {
        "product_title": main_dict.get("title", ""),
        "category":      main_dict.get("categories", ""),
        **main_dict.get("item_specs", {}),
    }
    primary_aspects = list(aspect_df["aspectname"])

    loop = asyncio.get_event_loop()
    try:
        _, audit_llm, _ = _build_llms()
        result = await loop.run_in_executor(
            _executor,
            lambda: review_ebay_listing(flat_data, primary_aspects, audit_llm),
        )
    except Exception as exc:
        log.error("eBay review error: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Review failed: {exc}")

    state["review_result"] = result
    return result


@app.post("/api/review/temu")
@limiter.limit("10/minute")
async def review_temu(request: Request,
                      screenshot: UploadFile = File(...),
                      user: dict = Depends(require_usage_quota)):
    """
    Full Temu flow: screenshot upload → Gemini Vision extraction →
    category resolution → Temu-specific review (IP rule, condition
    prohibition, hazmat flags). Returns extracted data + review report.
    """
    if not _resources_ready:
        raise HTTPException(status_code=503, detail="Server is still loading AI models. Please retry shortly.")

    content_type = screenshot.content_type or ""
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Upload must be an image (PNG/JPEG screenshot).")

    raw = await screenshot.read()
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large (max 8 MB).")

    import base64
    image_b64 = base64.b64encode(raw).decode("utf-8")

    from .review import extract_temu_screenshot, review_temu_listing
    from .pipeline import _build_llms, resolve_category

    if not user.get("is_admin"):
        increment_usage(user["id"])

    loop = asyncio.get_event_loop()

    def run() -> dict:
        _, audit_llm, gemini_llm = _build_llms()

        # 1. Vision extraction from screenshot
        flat_data = extract_temu_screenshot(image_b64, gemini_llm)

        # 2. Resolve eBay-style category → aspect schema (shared taxonomy)
        try:
            aspect_df, category_id, cat_results = resolve_category(
                {"category": flat_data.get("category", "")}
            )
            primary_aspects = list(aspect_df["aspectname"])
        except Exception:
            category_id, cat_results, primary_aspects = None, {}, [
                "Brand", "Manufacturer Part Number", "OE/OEM Part Number",
                "Placement on Vehicle", "Type", "Features",
            ]

        # 3. Temu-specific review
        review = review_temu_listing(flat_data, primary_aspects, audit_llm)

        return {
            "extracted":       flat_data,
            "category_id":     category_id,
            "category_match":  cat_results.get("candidates", []),
            "primary_aspects": primary_aspects,
            "review":          review,
        }

    try:
        result = await loop.run_in_executor(_executor, run)
    except Exception as exc:
        log.error("Temu review error: %s\n%s", exc, traceback.format_exc())
        raise HTTPException(status_code=502, detail=f"Temu review failed: {exc}")

    return result


# ══════════════════════════════════════════════════════════════════════════════
# CHAT
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/chat/{job_id}/stream")
async def chat_stream(job_id: str, request: ChatRequest,
                      user: dict = Depends(get_current_user)):
    state = _stage1_states.get(job_id)
    if not state:
        raise HTTPException(status_code=404, detail="No listing loaded for this job.")

    history = [{"role": m.role, "content": m.content} for m in request.history]

    async def generator():
        async for event in stream_chat(state, history, request.message):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
