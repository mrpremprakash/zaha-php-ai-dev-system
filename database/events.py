from typing import Optional

from database.db import get_connection


ALLOWED_ACTOR_TYPES = {"HUMAN", "AGENT", "SYSTEM"}


def record_event(
    feature_id: int,
    event_type: str,
    actor_type: str,
    actor_name: str,
    details: Optional[str] = None,
) -> int:
    if not isinstance(feature_id, int) or feature_id <= 0:
        raise ValueError("A valid feature ID is required")

    if not isinstance(event_type, str) or not event_type.strip():
        raise ValueError("Event type is required")

    actor_type = actor_type.strip().upper() if isinstance(actor_type, str) else ""

    if actor_type not in ALLOWED_ACTOR_TYPES:
        raise ValueError("Invalid actor type")

    if not isinstance(actor_name, str) or not actor_name.strip():
        raise ValueError("Actor name is required")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO workflow_events (
                feature_id,
                event_type,
                actor_type,
                actor_name,
                details
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                feature_id,
                event_type.strip(),
                actor_type,
                actor_name.strip(),
                details.strip() if details else None,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_events(
    feature_id: int,
    event_type: Optional[str] = None,
) -> list[dict]:
    connection = get_connection()

    try:
        if event_type:
            rows = connection.execute(
                """
                SELECT *
                FROM workflow_events
                WHERE feature_id = ? AND event_type = ?
                ORDER BY created_at DESC, id DESC
                """,
                (feature_id, event_type),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT *
                FROM workflow_events
                WHERE feature_id = ?
                ORDER BY created_at DESC, id DESC
                """,
                (feature_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()
