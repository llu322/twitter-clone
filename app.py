"""Server setup is supplied. Add your routes inside create_app."""
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
import sqlite3
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from db_create import initialize_database

HERE = Path(__file__).resolve().parent


@contextmanager
def connect(request):
    """Use with connect(request) as db to save changes and close the connection."""
    connection = sqlite3.connect(request.app.state.database_path)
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
        yield

    app = FastAPI(lifespan=lifespan)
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
                SELECT messages.id, messages.message, users.username, users.age,
                    messages.created_at
                FROM messages
                JOIN users ON messages.sender_id = users.id
                ORDER BY messages.created_at DESC, messages.id DESC
            """).fetchall()

        return templates.TemplateResponse(
            request=request, name="index.html", context={"messages": messages}
        )

    @app.get("/login")
    def login(request: Request):
        return templates.TemplateResponse(request=request, name="login.html")

    @app.get("/logout")
    def logout(request: Request):
        return templates.TemplateResponse(request=request, name="logout.html")

    @app.get("/create_message")
    def create_message(request: Request):
        return templates.TemplateResponse(request=request, name="create_message.html")

    @app.get("/create_user")
    def create_user(request: Request):
        return templates.TemplateResponse(request=request, name="create_user.html")

    return app


app = create_app()
