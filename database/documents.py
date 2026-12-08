from typing import Optional

from database.db import get_connection


ALLOWED_DOCUMENT_TYPES = {
    "SRS",
    "CODEBASE_REPORT",
    "IMPLEMENTATION_PLAN",
}

ALLOWED_DOCUMENT_STATUSES = {
    "DRAFT",
    "APPROVED",
    "REJECTED",
    "SUPERSEDED",
}


def create_document(
    feature_id: int,
    document_type: str,
    content: str,
    created_by: str,
) -> int:
    """
    Create a new document version.

    Each new version is stored as a separate database record.
    """
    content = content.strip()
    created_by = created_by.strip()

    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise ValueError(f"Invalid document type: {document_type}")

    if not content:
        raise ValueError("Document content cannot be empty.")

    if not created_by:
        raise ValueError("Created by cannot be empty.")

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT COALESCE(MAX(version), 0) + 1
            FROM documents
            WHERE feature_id = ?
              AND document_type = ?
            """,
            (feature_id, document_type),
        ).fetchone()

        next_version = row[0]

        cursor = connection.execute(
            """
            INSERT INTO documents (
                feature_id,
                document_type,
                version,
                content,
                created_by
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                feature_id,
                document_type,
                next_version,
                content,
                created_by,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_document(document_id: int) -> Optional[dict]:
    """Retrieve a document using its database ID."""
    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM documents
            WHERE id = ?
            """,
            (document_id,),
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def get_documents(
    feature_id: int,
    document_type: Optional[str] = None,
) -> list[dict]:
    """Retrieve document versions for a feature."""
    if (
        document_type is not None
        and document_type not in ALLOWED_DOCUMENT_TYPES
    ):
        raise ValueError(f"Invalid document type: {document_type}")

    connection = get_connection()

    try:
        if document_type:
            rows = connection.execute(
                """
                SELECT *
                FROM documents
                WHERE feature_id = ?
                  AND document_type = ?
                ORDER BY version DESC
                """,
                (feature_id, document_type),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT *
                FROM documents
                WHERE feature_id = ?
                ORDER BY document_type, version DESC
                """,
                (feature_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def update_document_status(
    document_id: int,
    new_status: str,
) -> bool:
    """
    Update document status.

    APPROVED and REJECTED decisions must go through
    database.approvals.record_approval().
    Approved documents cannot be modified.
    """

    if new_status not in ALLOWED_DOCUMENT_STATUSES:
        raise ValueError(f"Invalid document status: {new_status}")

    if new_status in {"APPROVED", "REJECTED"}:
        raise ValueError(
            "Approval decisions must be recorded using record_approval()."
        )

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT status
            FROM documents
            WHERE id = ?
            """,
            (document_id,),
        ).fetchone()

        if row is None:
            return False

        if row["status"] == "APPROVED":
            raise ValueError(
                "Approved documents cannot be modified."
            )

        cursor = connection.execute(
            """
            UPDATE documents
            SET status = ?
            WHERE id = ?
            """,
            (new_status, document_id),
        )

        connection.commit()
        return cursor.rowcount > 0

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()