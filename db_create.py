from pathlib import Path
import sqlite3
from contextlib import closing


def initialize_database(database_path="social.db"):
    """Create a missing database at this path; preserve an existing one."""
    database = Path(database_path)
    if database.exists():
        return
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(database)) as connection:
        connection.executescript(schema)


if __name__ == "__main__":
    initialize_database()
