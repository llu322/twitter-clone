# Campus Board

Campus Board is a social platform where students can share campus
updates, create profiles, and interact with other students.

## Live Website

https://twitter-clone-lloyd.onrender.com/

## Features

### Core Features (25 points)
- Home feed (5 points)
- Sign up (5 points)
- Log in (5 points)
- Create a message (5 points)
- Log out (5 points)

### Additional Features (15 points)
- Edit and delete posts (5 points)
- User profiles and editable bios (5 points)
- Replies (5 points)

### Testing and Deployment
- Automated testing and live bug demonstration (5 points)
- Render deployment (3 points)

## Installation

```bash
python -m pip install -r requirements.txt
python db_create.py
```

## Run Locally

```bash
python -m uvicorn app:app --reload
```

Open http://127.0.0.1:8000/

## Run Automated Tests

```bash
python -m pytest
```

Each test uses a temporary SQLite database to keep test data
separate from the main application database.

## Demo Setup

If Render resets the database, the application automatically
recreates the database and sample posts on startup.

Create a new account, log in, and publish a message to demonstrate
editing, deleting, and updating a profile. Reply to an existing
sample post to demonstrate replies.