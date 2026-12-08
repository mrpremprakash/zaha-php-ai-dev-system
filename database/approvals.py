from typing import Optional

from database.db import get_connection


ALLOWED_DECISIONS = {"APPROVED", "REJECTED"}


def record_approval(
    document_id: int,
    decision: str,
    approved_by: str,
    comments: Optional[str] = None,
) -> int:
    """
    Record a human approval or rejection for a document.

    Each document version can receive only one decision.
    A new document version is required for another review.
    """

    if not isinstance(document_id, int) or document_id <= 0:
        raise ValueError("A valid document ID is required")

    decision = decision.strip().upper() if isinstance(decision, str) else ""

    if decision not in ALLOWED_DECISIONS:
        raise ValueError("Decision must be APPROVED or REJECTED")

    if not isinstance(approved_by, str) or not approved_by.strip():
        raise ValueError("Approver identity is required")

    if comments is not None and not isinstance(comments, str):
        raise ValueError("Comments must be a string or None")

    approved_by = approved_by.strip()
    comments = comments.strip() if comments else None

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        document = connection.execute(
            """
            SELECT id, status
            FROM documents
            WHERE id = ?
            """,
            (document_id,),
        ).fetchone()

        if document is None:
            raise ValueError("Document not found")

        if document["status"] != "DRAFT":
            raise ValueError(
                "Only draft documents can receive an approval decision"
            )

        existing = connection.execute(
            """
            SELECT id
            FROM approvals
            WHERE document_id = ?
            """,
            (document_id,),
        ).fetchone()

        if existing:
            raise ValueError(
                "A decision has already been recorded for this document version"
            )

        cursor = connection.execute(
            """
            INSERT INTO approvals (
                document_id,
                decision,
                actor_type,
                approved_by,
                comments
            )
            VALUES (?, ?, 'HUMAN', ?, ?)
            """,
            (document_id, decision, approved_by, comments),
        )

        approval_id = cursor.lastrowid

        connection.execute(
            """
            UPDATE documents
            SET status = ?
            WHERE id = ?
            """,
            (decision, document_id),
        )

        connection.commit()
        return approval_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_approval(document_id: int) -> Optional[dict]:
    """Retrieve the decision recorded for a document version."""

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM approvals
            WHERE document_id = ?
            ORDER BY decided_at DESC, id DESC
            LIMIT 1
            """,
            (document_id,),
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def get_approvals(document_id: int) -> list[dict]:
    """Retrieve approval records for a document version."""

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM approvals
            WHERE document_id = ?
            ORDER BY decided_at DESC, id DESC
            """,
            (document_id,),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()
