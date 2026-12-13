"""Local single-workspace accounts. Only the first setup creates users."""
from contextlib import closing
import hashlib
import secrets
import time

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, SecretStr

ROLES = {"Sam": "requester", "Lee": "engineer", "Reviewer": "approver"}
COOKIE = "credresolve_sid"
LIFETIME = 8 * 3600


class Setup(BaseModel):
    passwords: dict[str, SecretStr]


class Login(BaseModel):
    name: str
    password: SecretStr


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3,
                          maxmem=64 * 1024**2)


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def install(api, connect, provider):
    with closing(connect()) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS accounts (
                name TEXT PRIMARY KEY, salt BLOB NOT NULL, verifier BLOB NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                digest BLOB PRIMARY KEY, name TEXT NOT NULL, expires INTEGER NOT NULL
            );
        """)

    @api.middleware("http")
    async def origin_check(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method == "POST" and origin and origin != str(request.base_url).rstrip("/"):
            return Response(status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        return response

    def identity(request: Request):
        token = request.cookies.get(COOKIE, "")
        with closing(connect()) as db:
            row = db.execute("SELECT name FROM sessions WHERE digest=? AND expires>?",
                             (digest(token), time.time())).fetchone()
        if not row:
            raise HTTPException(401, "Sign in to continue")
        request.state.name = row["name"]
        return dict(name=row["name"], role=ROLES[row["name"]])

    @api.get("/auth/status")
    def status(request: Request):
        with closing(connect()) as db:
            ready = bool(db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone())
        try:
            user = identity(request)
        except HTTPException:
            user = None
        return dict(ready=ready, user=user, roles=ROLES, provider=provider())

    @api.post("/auth/setup")
    def setup(body: Setup, request: Request):
        if request.client.host not in ("127.0.0.1", "::1", "testclient"):
            raise HTTPException(403, "Run setup on this computer")
        values = {name: value.get_secret_value() for name, value in body.passwords.items()}
        if (set(values) != set(ROLES) or len(set(values.values())) != len(ROLES)
                or any(not 12 <= len(p.strip()) <= 128 for p in values.values())):
            raise HTTPException(422, "Choose three distinct passwords of 12 to 128 characters")
        with closing(connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM accounts").fetchone():
                raise HTTPException(409, "Workspace is already configured")
            for name, password in values.items():
                salt = secrets.token_bytes(16)
                db.execute("INSERT INTO accounts VALUES (?,?,?)", (name, salt, derive(password, salt)))
        return dict(ready=True)

    @api.post("/auth/login")
    def login(body: Login, request: Request, response: Response):
        with closing(connect()) as db, db:
            row = db.execute("SELECT * FROM accounts WHERE name=?", (body.name,)).fetchone()
            if not row or not secrets.compare_digest(row["verifier"], derive(
                    body.password.get_secret_value(), row["salt"])):
                raise HTTPException(401, "Incorrect account or password")
            token = secrets.token_urlsafe(32)
            now = int(time.time())
            db.execute("DELETE FROM sessions WHERE expires<=? OR digest=?",
                       (now, digest(request.cookies.get(COOKIE, ""))))
            db.execute("INSERT INTO sessions VALUES (?,?,?)", (digest(token), body.name, now + LIFETIME))
        response.set_cookie(COOKIE, token, max_age=LIFETIME, httponly=True,
                            secure=request.url.scheme == "https", samesite="strict")
        return dict(name=body.name, role=ROLES[body.name])

    @api.post("/auth/logout")
    def logout(request: Request, response: Response):
        with closing(connect()) as db, db:
            db.execute("DELETE FROM sessions WHERE digest=?", (digest(request.cookies.get(COOKIE, "")),))
        response.delete_cookie(COOKIE)
        return dict(ok=True)

    return identity


def require(request: Request, actor=None, role=None):
    name = request.state.name
    if (actor is not None and actor != name) or (role and ROLES[name] != role):
        raise HTTPException(403, "This action is not available to your account")
    return name
