from typing import Optional

from database.db import get_connection


ALLOWED_IMPORTANCE = {
    "ESSENTIAL",
    "OPTIONAL",
}

ALLOWED_QUESTION_STATUSES = {
    "OPEN",
    "ANSWERED",
    "DEFERRED",
    "CANCELLED",
}


def create_question(
    feature_id: int,
    question_key: str,
    question: str,
    importance: str = "ESSENTIAL",
) -> int:
    """Create an open question and return its database ID."""
    question_key = question_key.strip()
    question = question.strip()

    if not question_key:
        raise ValueError("Question key cannot be empty.")

    if not question:
        raise ValueError("Question cannot be empty.")

    if importance not in ALLOWED_IMPORTANCE:
        raise ValueError(f"Invalid question importance: {importance}")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO open_questions (
                feature_id,
                question_key,
                question,
                importance
            )
            VALUES (?, ?, ?, ?)
            """,
            (feature_id, question_key, question, importance),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_questions(
    feature_id: int,
    status: Optional[str] = None,
) -> list[dict]:
    """Retrieve questions for a feature, optionally filtered by status."""
    if status is not None and status not in ALLOWED_QUESTION_STATUSES:
        raise ValueError(f"Invalid question status: {status}")

    connection = get_connection()

    try:
        if status:
            rows = connection.execute(
                """
                SELECT *
                FROM open_questions
                WHERE feature_id = ?
                  AND status = ?
                ORDER BY id
                """,
                (feature_id, status),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT *
                FROM open_questions
                WHERE feature_id = ?
                ORDER BY id
                """,
                (feature_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def add_question_answer(
    question_id: int,
    answer: str,
    answered_by: str,
) -> int:
    """
    Record an answer and preserve previous answers.

    This function does not automatically mark the question as answered.
    The caller must explicitly update its status.
    """
    answer = answer.strip()
    answered_by = answered_by.strip()

    if not answer:
        raise ValueError("Answer cannot be empty.")

    if not answered_by:
        raise ValueError("Answered by cannot be empty.")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO question_answers (
                question_id,
                answer,
                answered_by
            )
            VALUES (?, ?, ?)
            """,
            (question_id, answer, answered_by),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def update_question_status(
    question_id: int,
    new_status: str,
) -> bool:
    """Update question status and its updated timestamp."""
    if new_status not in ALLOWED_QUESTION_STATUSES:
        raise ValueError(f"Invalid question status: {new_status}")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE open_questions
            SET status = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ?
            """,
            (new_status, question_id),
        )

        connection.commit()
        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

def get_question_answers(question_id: int) -> list[dict]:
    """
    Retrieve the complete answer history for a question.
    Oldest answers are returned first.
    """

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM question_answers
            WHERE question_id = ?
            ORDER BY answered_at, id
            """,
            (question_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()