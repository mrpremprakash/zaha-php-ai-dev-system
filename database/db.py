import sqlite3
from pathlib import Path


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_ROOT / "data" / "workflow.db"
MIGRATIONS_PATH = PROJECT_ROOT / "database" / "migrations"


def get_connection() -> sqlite3.Connection:
    """
    Open a SQLite connection with foreign-key enforcement enabled.
    """
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def initialize_database() -> None:
    """
    Create the workflow database and apply pending SQL migrations.
    """
    MIGRATIONS_PATH.mkdir(parents=True, exist_ok=True)

    connection = get_connection()

    try:
        current_version = connection.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        migration_files = sorted(MIGRATIONS_PATH.glob("*.sql"))

        for migration_file in migration_files:
            try:
                migration_version = int(
                    migration_file.stem.split("_", 1)[0]
                )
            except ValueError as error:
                raise ValueError(
                    f"Invalid migration filename: {migration_file.name}"
                ) from error

            if migration_version <= current_version:
                continue

            expected_version = current_version + 1

            if migration_version != expected_version:
                raise RuntimeError(
                    f"Migration sequence error: expected version "
                    f"{expected_version}, found {migration_version}"
                )

            migration_sql = migration_file.read_text(encoding="utf-8")

            print(f"Applying migration: {migration_file.name}")

            try:
                connection.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + migration_sql
                    + "\nCOMMIT;"
                )
            except Exception:
                if connection.in_transaction:
                    connection.rollback()
                raise

            applied_version = connection.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if applied_version != migration_version:
                raise RuntimeError(
                    f"Migration {migration_file.name} did not set "
                    f"the expected schema version. "
                    f"Expected {migration_version}, got {applied_version}"
                )

            current_version = applied_version

        print(
            f"Database initialized successfully. "
            f"Schema version: {current_version}"
        )

    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()
