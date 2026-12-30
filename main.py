from contextlib import asynccontextmanager
import os
import asyncpg
from fastapi import FastAPI, Request, Depends, HTTPException, Response, Cookie
from datetime import datetime, timedelta, timezone
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi.staticfiles import StaticFiles
from router import Router
from configs.database_client import DatabaseClient
from configs.models import TEST_USER_ID
from configs.formatting import last_agent_used
from configs.auth import verify_password
import secrets

TOKEN_DAYS = 30

load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await asyncpg.create_pool(
        user=os.getenv("DB_USER"),  
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST") or None,
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
    )
    app.state.db = DatabaseClient(pool)
    yield
    await pool.close()

app = FastAPI(lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

async def current_user(req: Request, session_token: str = Cookie(default=None)):
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    row = await req.app.state.db.get_token(session_token)
    if row is None:
        raise HTTPException(status_code=401, detail="Session expired")

    return row["user_id"]

class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/login")
async def login(body: LoginRequest, response: Response, req: Request):
    db = req.app.state.db
    user = await db.get_user_by_name(body.username.strip())

    if user is None or not verify_password(body.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)
    await db.create_token(token, user["user_id"], expires)

    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=TOKEN_DAYS * 86400,
    )
    return {"user_name": user["user_name"]}

@app.get("/me")
async def me(req: Request, user_id=Depends(current_user)):
    user = await req.app.state.db.get_user_by_id(user_id)
    return {"user_name": user["user_name"]}


@app.post("/logout")
async def logout(response: Response, req: Request, session_token: str = Cookie(default=None)):
    if session_token:
        await req.app.state.db.delete_token(session_token)
    response.delete_cookie("session_token")
    return {"ok": True}

class ChatRequest(BaseModel):
    prompt: str

# STEP 2: first prompt on the landing page — creates session_id, names it, classifies + responds
@app.post("/start_chat")
async def start_chat(request: ChatRequest, req: Request, user_id=Depends(current_user)):
    router = Router(user_prompt=request.prompt, user_id=user_id, db=req.app.state.db)
    db = req.app.state.db
    await router.initialize_session()

    goal, follow_on, history = await router.need_user_reponse()
    if follow_on["follow_on_question"]:
        await db.save_pending_plan(router.session_id, {
            "goal": goal, "history": history, "follow_on": follow_on
        })
        return {"response": follow_on["router_agent_question"], "session_id": router.session_id}

    intent = await router.intent_classifier(history)
    result = await router.route(goal, history, intent)
    return {"response": result, "session_id": router.session_id}

@app.post("/chat/{session_id}")
async def chat(session_id: str, request: ChatRequest, req: Request,  user_id=Depends(current_user)):
    router = Router(user_prompt=request.prompt, user_id=user_id, session_id=session_id, db=req.app.state.db)
    db = req.app.state.db
    if not await db.session_belongs_to(session_id, user_id):
        raise HTTPException(status_code=404, detail="Not found")
    
    pending = await db.get_pending_plan(session_id)

    if pending is None:
        history = await db.get_session_history(session_id)
        previous = last_agent_used(history)                         

        if previous:
            # Conversation already underway — the specialist has history, skip clarification
            goal = request.prompt
            intent = await router.intent_classifier(history)
        else:
            # First real turn in this session — clarification can still earn its keep
            goal, follow_on, history = await router.need_user_reponse()
            if follow_on["follow_on_question"]:
                await db.save_pending_plan(session_id, {
                    "goal": goal, "history": history, "follow_on": follow_on,
                    "rounds": 1
                })
                return {"response": follow_on["router_agent_question"], "session_id": session_id}
            intent = await router.intent_classifier(history)
    else:
        live_history = await db.get_session_history(session_id)
        goal, history, intent = await router.planner_refactor(
            goal=pending["goal"],
            user_response=request.prompt,
            history=live_history,
        )
        if intent == "not determined yet":
            rounds = pending.get("rounds", 0) + 1
            if rounds > 3:
                intent = await router.intent_classifier(history)
            else:
                await db.save_pending_plan(session_id, {
                    "goal": goal, "history": history, "rounds": rounds
                })
                return {"response": history[-1]["agent_response"], "session_id": session_id}

    await db.clear_pending_plan(session_id)
    result = await router.route(goal, history, intent)
    return {"response": result, "session_id": session_id}

# STEP 3.1: pulling a past session's history to resume it
@app.get("/sessions/{session_id}")
async def get_session(session_id: str, req: Request, user_id=Depends(current_user)):
    db = req.app.state.db

    if not await db.session_belongs_to(session_id, user_id):
        raise HTTPException(status_code=404, detail="Not found")

    history = await db.get_session_history(session_id)
    return {"session_id": session_id, "history": history}

# for the session-picker list
@app.get("/sessions")
async def list_sessions(req: Request, user_id=Depends(current_user)):
    sessions = await req.app.state.db.list_sessions(user_id)
    return {"sessions": sessions}




# after the other routes are defined
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")