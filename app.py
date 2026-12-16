"""Server setup is supplied. Add your routes inside create_app."""
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
import sqlite3
from fastapi import FastAPI, Form, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from pwdlib import PasswordHash
from db_create import initialize_database
import os
import secrets
from starlette.middleware.sessions import SessionMiddleware

HERE = Path(__file__).resolve().parent
password_hash = PasswordHash.recommended()


@contextmanager
def connect(request):
    """Use with connect(request) as db to save changes and close the connection."""
    connection = sqlite3.connect(request.app.state.database_path)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def create_app(database_path="social.db"):
    # Initialization waits until the server or TestClient starts this app.
    # Importing this module does not open the normal database.
    @asynccontextmanager
    async def lifespan(app):
        initialize_database(app.state.database_path)
        db = sqlite3.connect(app.state.database_path)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                columns = db.execute("PRAGMA table_info(messages)").fetchall()
                if not any(column[1] == "edited_at" for column in columns):
                    db.execute("ALTER TABLE messages ADD COLUMN edited_at TEXT")
                user_columns = db.execute("PRAGMA table_info(users)").fetchall()
                if not any(column[1] == "bio" for column in user_columns):
                    db.execute("ALTER TABLE users ADD COLUMN bio TEXT NOT NULL DEFAULT ''")
                db.execute("""
                    CREATE TABLE IF NOT EXISTS replies (
                        id INTEGER PRIMARY KEY,
                        message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
                        sender_id INTEGER NOT NULL REFERENCES users(id),
                        body TEXT NOT NULL
                    )
                """)
        finally:
            db.close()
        yield

    app = FastAPI(lifespan=lifespan)
    app.add_middleware(
        SessionMiddleware,
        secret_key=os.getenv("SESSION_SECRET") or secrets.token_urlsafe(32),
        https_only=os.getenv("SESSION_HTTPS_ONLY") == "1",
    )
    app.state.database_path = Path(database_path).resolve()
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")

    @app.get("/health")
    def health():
        return {"status": "ready"}

    @app.get("/")
    def home(request: Request):
        with connect(request) as db:
            messages = db.execute("""
                SELECT messages.id, messages.sender_id, messages.message,
                       users.username, users.age, messages.created_at,
                       messages.edited_at
                FROM messages
                JOIN users ON messages.sender_id = users.id
                ORDER BY messages.created_at DESC, messages.id DESC
            """).fetchall()

            replies = db.execute("""
                SELECT replies.message_id, replies.sender_id,
                       replies.body, users.username
                FROM replies
                JOIN users ON replies.sender_id = users.id
                ORDER BY replies.id
            """).fetchall()

        replies_by_post = {}
        for reply in replies:
            replies_by_post.setdefault(reply["message_id"], []).append(reply)

        return templates.TemplateResponse(
            request=request, name="index.html", context={"messages": messages, "replies_by_post": replies_by_post},
        )

    @app.get("/login")
    def login(request: Request):
        return templates.TemplateResponse(request=request, name="login.html")
    
    @app.post("/login")
    def submit_login(
        request: Request,
        username: str = Form(...),
        password: str = Form(...),
    ):
        with connect(request) as db:
            user = db.execute(
                "SELECT id, password FROM users WHERE username = ?",
                (username.strip(),),
            ).fetchone()

        if (
            user is None
            or not user["password"].startswith("$argon2id$")
            or not password_hash.verify(password, user["password"])
        ):
            return templates.TemplateResponse(
                request=request,
                name="login.html",
                context={"error": "Invalid username or password."},
                status_code=401,
            )

        request.session.clear()
        request.session["user_id"] = user["id"]
        return RedirectResponse(url="/", status_code=303)

    @app.get("/logout")
    def logout(request: Request):
        request.session.clear()
        return templates.TemplateResponse(request=request, name="logout.html")

    @app.post("/logout")
    def submit_logout(request: Request):
        request.session.clear()
        return RedirectResponse(url="/", status_code=303)

    @app.get("/create_message")
    def create_message(request: Request):
        return templates.TemplateResponse(
            request=request, name="create_message.html"
        )

    @app.post("/create_message")
    def submit_create_message(request: Request, message: str = Form(...)):
        user_id = request.session.get("user_id")
        if user_id is None:
            return RedirectResponse(url="/login", status_code=303)

        message = message.strip()
        if not message:
            return templates.TemplateResponse(
                request=request,
                name="create_message.html",
                context={"error": "Write a message before posting."},
                status_code=400,
            )

        with connect(request) as db:
            db.execute(
                "INSERT INTO messages (sender_id, message) VALUES (?, ?)",
                (user_id, message),
            )

        return RedirectResponse(url="/", status_code=303)

    @app.get("/create_user")
    def create_user(request: Request):
        return templates.TemplateResponse(request=request, name="create_user.html")

    @app.post("/create_user")
    def submit_create_user(
        request: Request,
        username: str = Form(...),
        password: str = Form(...),
        confirm: str = Form(...),
        age: int | None = Form(None),
    ):
        username = username.strip()
        if not username or not password.strip():
            return templates.TemplateResponse(
                request=request,
                name="create_user.html",
                context={"error": "Enter a username and password."},
                status_code=400,
            )

        if password != confirm:
            return templates.TemplateResponse(
                request=request,
                name="create_user.html",
                context={"error": "Passwords do not match."},
                status_code=400,
            )

        try:
            with connect(request) as db:
                db.execute(
                    "INSERT INTO users (username, password, age) VALUES (?, ?, ?)",
                    (username, password_hash.hash(password), age),
                )

        except sqlite3.IntegrityError:
            return templates.TemplateResponse(
                request=request,
                name="create_user.html",
                context={"error": "That username is already taken."},
                status_code=409,
            )

        return RedirectResponse(url="/login", status_code=303)
    
    @app.post("/messages/{message_id}/delete")
    def delete_message(request: Request, message_id: int):
        user_id = request.session.get("user_id")
        if user_id is None:
            return RedirectResponse(url="/login", status_code=303)

        with connect(request) as db:
            result = db.execute(
                "DELETE FROM messages WHERE id = ? AND sender_id = ?",
                (message_id, user_id),
            )
            if result.rowcount == 0:
                return templates.TemplateResponse(
                    request=request,
                    name="create_message.html",
                    context={"error": "You can only delete your own posts."},
                    status_code=404,
                )

        return RedirectResponse(url="/", status_code=303)
    
    @app.post("/messages/{message_id}/edit")
    def edit_message(request: Request, message_id: int, message: str = Form(...)):
        user_id = request.session.get("user_id")
        if user_id is None:
            return RedirectResponse(url="/login", status_code=303)

        message = message.strip()
        if not message:
            return RedirectResponse(url="/", status_code=303)

        with connect(request) as db:
            result = db.execute(
                """
                UPDATE messages
                SET message = ?, edited_at = CURRENT_TIMESTAMP
                WHERE id = ? AND sender_id = ?
                """,
                (message, message_id, user_id),
            )
            if result.rowcount == 0:
                return RedirectResponse(url="/", status_code=303)

        return RedirectResponse(url="/", status_code=303)

    @app.get("/profiles/{user_id}")
    def profile(request: Request, user_id: int):
        with connect(request) as db:
            author = db.execute(
                "SELECT id, username, bio FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
            if author is None:
                raise HTTPException(status_code=404, detail="Profile not found")

            posts = db.execute(
                """
                SELECT message, created_at FROM messages
                WHERE sender_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT 10
                """,
                (user_id,),
            ).fetchall()

        return templates.TemplateResponse(
            request=request,
            name="profile.html",
            context={"author": author, "posts": posts},
        )

    @app.post("/profiles/{user_id}")
    def update_profile(request: Request, user_id: int, bio: str = Form("")):
        if request.session.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="You can only edit your own bio")

        with connect(request) as db:
            db.execute("UPDATE users SET bio = ? WHERE id = ?", (bio.strip(), user_id))

        return RedirectResponse(url=f"/profiles/{user_id}", status_code=303)

    @app.post("/messages/{message_id}/reply")
    def submit_reply(request: Request, message_id: int, body: str = Form(...)):
        user_id = request.session.get("user_id")
        if user_id is None:
            return RedirectResponse(url="/login", status_code=303)

        body = body.strip()
        if not body:
            raise HTTPException(status_code=400, detail="Write a reply first")

        with connect(request) as db:
            result = db.execute(
                """
                INSERT INTO replies (message_id, sender_id, body)
                SELECT id, ?, ? FROM messages WHERE id = ?
                """,
                (user_id, body, message_id),
            )
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="Post not found")

        return RedirectResponse(url="/", status_code=303)
    
    return app


app = create_app()
