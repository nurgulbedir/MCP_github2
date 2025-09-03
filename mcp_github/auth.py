from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import RedirectResponse
import httpx
import os
from urllib.parse import urlencode
import secrets
import json

from core.config import settings

# --- FastAPI Uygulaması ---
app = FastAPI(title=settings.APP_NAME)

# --- Session Storage ---
SESSIONS_FILE = "sessions.json"

def load_sessions():
    if os.path.exists(SESSIONS_FILE) and os.path.getsize(SESSIONS_FILE) > 0:
        with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}
    return {}

def save_sessions(sessions_data):
    with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
        json.dump(sessions_data, f, indent=4, ensure_ascii=False)

sessions = load_sessions()

# --- Dependencies ---
async def get_current_session(session_id: str):
    if session_id not in sessions or "user" not in sessions[session_id]:
        raise HTTPException(status_code=401, detail="Geçersiz veya süresi dolmuş oturum")
    return sessions[session_id]

# --- OAuth Login ---
@app.get("/auth/login")
async def github_login():
    state = secrets.token_urlsafe(32)
    sessions[state] = {"created": True}
    save_sessions(sessions)

    params = {
        "client_id": settings.GITHUB_CLIENT_ID,
        "redirect_uri": settings.REDIRECT_URI,
        "scope": "user:email repo read:org",
        "state": state,
        "allow_signup": "true"
    }

    github_auth_url = f"https://github.com/login/oauth/authorize?{urlencode(params)}"
    return RedirectResponse(url=github_auth_url)

# --- OAuth Callback ---
@app.get("/auth/callback")
async def github_callback(request: Request):
    code = request.query_params.get("code")
    state = request.query_params.get("state")

    if not code:
        raise HTTPException(status_code=400, detail="Authorization code bulunamadı.")
    if not state or state not in sessions:
        raise HTTPException(status_code=400, detail="Geçersiz veya süresi dolmuş state parametresi.")

    token_data = {
        "client_id": settings.GITHUB_CLIENT_ID,
        "client_secret": settings.GITHUB_CLIENT_SECRET,
        "code": code,
        "redirect_uri": settings.REDIRECT_URI
    }

    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            "https://github.com/login/oauth/access_token",
            data=token_data,
            headers={"Accept": "application/json"}
        )
        token_json = token_response.json()
        access_token = token_json.get("access_token")
        if not access_token:
            raise HTTPException(status_code=400, detail="Access token bulunamadı.")

        user_response = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"}
        )
        user_data = user_response.json()

        sessions[state].update({"access_token": access_token, "user": user_data})
        save_sessions(sessions)

    # Burada artık Streamlit’e yönlendirme yapabilirsin
    return RedirectResponse(url=f"http://localhost:8501?session_id={state}")

# --- API Endpoints ---
@app.get("/api/user")
async def get_user_api(current_session: dict = Depends(get_current_session)):
    return current_session["user"]

@app.get("/api/repos")
async def get_repos_api(current_session: dict = Depends(get_current_session)):
    access_token = current_session["access_token"]

    async with httpx.AsyncClient() as client:
        repos_response = await client.get(
            "https://api.github.com/user/repos",
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
            params={"sort": "updated", "per_page": 50}
        )
        return repos_response.json()

@app.get("/logout")
async def logout(session_id: str):
    if session_id in sessions:
        del sessions[session_id]
        save_sessions(sessions)
    return {"message": "Çıkış yapıldı"}

# Run
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, port=8002)
