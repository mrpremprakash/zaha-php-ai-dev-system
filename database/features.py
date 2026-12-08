from typing import Optional

from database.db import get_connection


ALLOWED_FEATURE_STATUSES = {
    "NEW",
    "REQUIREMENTS_CLARIFICATION",
    "AWAITING_APPROVAL",
    "READY_FOR_PLANNING",
    "PLANNING",
    "PLAN_READY",
    "READY_FOR_DEVELOPMENT",
    "IN_DEVELOPMENT",
    "IN_REVIEW",
    "READY_FOR_RELEASE",
    "RELEASED",
    "BLOCKED",
    "CANCELLED",
}


def create_feature(
    feature_key: str,
    title: str,
    description: str,
) -> int:
    """
    Create a feature and return its database ID.
    """
    feature_key = feature_key.strip()
    title = title.strip()
    description = description.strip()

    if not feature_key:
        raise ValueError("Feature key cannot be empty.")

    if not title:
        raise ValueError("Feature title cannot be empty.")

    if not description:
        raise ValueError("Feature description cannot be empty.")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO features (
                feature_key,
                title,
                description
            )
            VALUES (?, ?, ?)
            """,
            (feature_key, title, description),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_feature(feature_id: int) -> Optional[dict]:
    """
    Retrieve a feature using its database ID.
    """
    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM features
            WHERE id = ?
            """,
            (feature_id,),
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def get_feature_by_key(feature_key: str) -> Optional[dict]:
    """
    Retrieve a feature using its unique feature key.
    """
    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM features
            WHERE feature_key = ?
            """,
            (feature_key.strip(),),
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def update_feature_status(
    feature_id: int,
    new_status: str,
) -> bool:
    """
    Update a feature's workflow status.

    Returns True if a feature was updated, otherwise False.
    """
    if new_status not in ALLOWED_FEATURE_STATUSES:
        raise ValueError(f"Invalid feature status: {new_status}")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE features
            SET status = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (new_status, feature_id),
        )

        connection.commit()
        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
