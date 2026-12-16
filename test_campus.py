"""Campus Board feature tests. Run with python -m pytest."""
import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from app import create_app


@pytest.fixture
def client(tmp_path):
    # Each test gets a new browser session and a separate database.
    with TestClient(create_app(tmp_path / "test.db")) as browser:
        yield browser


@pytest.fixture
def account(client):
    credentials = {"username": "poppa_reader", "password": "coffee-at-4"}
    response = client.post(
        "/create_user",
        data={**credentials, "confirm": credentials["password"], "age": "21"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    return credentials


def home(client):
    response = client.get("/")
    assert response.status_code == 200
    return BeautifulSoup(response.text, "html.parser")


def test_signup_login_post(client, account):
    client.post("/login", data=account)
    assert home(client).select_one('nav a[href="/logout"]') is not None

    message = "Anyone studying in Poppa tonight?"
    client.post("/create_message", data={"message": message})
    posts = home(client).select("article")
    matches = [post for post in posts if post.find("p").get_text(strip=True) == message]
    assert len(matches) == 1, f"Expected one post with the text: {message}"
    author = matches[0].select_one('a[href^="/profiles/"]')
    assert author.get_text(strip=True) == account["username"]


def test_wrong_password(client, account):
    response = client.post("/login", data={**account, "password": "wrong"})
    assert response.status_code == 401
    page = home(client)
    assert page.select_one('nav a[href="/login"]') is not None
    assert page.select_one('nav a[href="/logout"]') is None


def test_logged_out_post(client):
    message = "This signed-out post should never appear"
    response = client.post("/create_message", data={"message": message}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert message not in home(client).get_text()


def test_login_treats_sql_as_text(client, account):
    # SQL punctuation in a username must be handled as ordinary input.
    invalid = {**account, "username": "reader'; SELECT 'sample'"}
    response = client.post("/login", data=invalid)
    assert response.status_code == 401
    assert home(client).select_one('nav a[href="/logout"]') is None

    client.post("/login", data=account)
    assert home(client).select_one('nav a[href="/logout"]') is not None
