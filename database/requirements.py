from typing import Optional

from database.db import get_connection


ALLOWED_REQUIREMENT_TYPES = {
    "FUNCTIONAL",
    "NON_FUNCTIONAL",
}

ALLOWED_CLASSIFICATIONS = {
    "CONFIRMED",
    "SUGGESTED",
    "OUT_OF_SCOPE",
}

ALLOWED_REQUIREMENT_STATUSES = {
    "ACTIVE",
    "SUPERSEDED",
}


def create_requirement(
    feature_id: int,
    requirement_key: str,
    requirement_type: str,
    classification: str,
    description: str,
    source: Optional[str] = None,
) -> int:
    """
    Save a requirement and return its database ID.
    """
    requirement_key = requirement_key.strip()
    description = description.strip()

    if not requirement_key:
        raise ValueError("Requirement key cannot be empty.")

    if not description:
        raise ValueError("Requirement description cannot be empty.")

    if requirement_type not in ALLOWED_REQUIREMENT_TYPES:
        raise ValueError(f"Invalid requirement type: {requirement_type}")

    if classification not in ALLOWED_CLASSIFICATIONS:
        raise ValueError(f"Invalid classification: {classification}")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO requirements (
                feature_id,
                requirement_key,
                requirement_type,
                classification,
                description,
                source
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                feature_id,
                requirement_key,
                requirement_type,
                classification,
                description,
                source,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_requirements(
    feature_id: int,
    classification: Optional[str] = None,
) -> list[dict]:
    """
    Retrieve requirements for a feature.

    Optionally filter by classification.
    """
    if (
        classification is not None
        and classification not in ALLOWED_CLASSIFICATIONS
    ):
        raise ValueError(f"Invalid classification: {classification}")

    connection = get_connection()

    try:
        if classification:
            rows = connection.execute(
                """
                SELECT *
                FROM requirements
                WHERE feature_id = ?
                  AND classification = ?
                ORDER BY requirement_key
                """,
                (feature_id, classification),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT *
                FROM requirements
                WHERE feature_id = ?
                ORDER BY requirement_key
                """,
                (feature_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def update_requirement_status(
    requirement_id: int,
    new_status: str,
) -> bool:
    """
    Update a requirement's status.

    Returns True if a requirement was updated, otherwise False.
    """
    if new_status not in ALLOWED_REQUIREMENT_STATUSES:
        raise ValueError(f"Invalid requirement status: {new_status}")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE requirements
            SET status = ?
            WHERE id = ?
            """,
            (new_status, requirement_id),
        )

        connection.commit()
        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
