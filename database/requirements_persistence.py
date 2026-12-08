from typing import Optional

from database.db import get_connection
from database.requirements import (
    ALLOWED_REQUIREMENT_TYPES,
    ALLOWED_CLASSIFICATIONS,
)
from database.questions import ALLOWED_IMPORTANCE
from database.documents import ALLOWED_DOCUMENT_TYPES


def persist_requirements_package(
    feature_id: int,
    requirements: list[dict],
    questions: list[dict],
    srs_content: str,
    created_by: str = "requirements_analyst_agent",
    supersede_requirement_keys: Optional[list[str]] = None,
) -> dict:
    """
    Persist a complete requirements package atomically.

    Existing requirement keys are updated.
    New requirement keys are inserted.
    Only explicitly supplied keys are superseded.

    Existing question statuses and answer histories are preserved.
    A new DRAFT SRS document version is created.

    All changes commit together or roll back together.
    """

    if (
        not isinstance(feature_id, int)
        or isinstance(feature_id, bool)
        or feature_id <= 0
    ):
        raise ValueError("A valid positive feature ID is required.")

    if not isinstance(requirements, list):
        raise ValueError("Requirements must be a list.")

    if not isinstance(questions, list):
        raise ValueError("Questions must be a list.")

    if not isinstance(srs_content, str) or not srs_content.strip():
        raise ValueError("SRS content cannot be empty.")

    if not isinstance(created_by, str) or not created_by.strip():
        raise ValueError("Created by cannot be empty.")

    if supersede_requirement_keys is None:
        supersede_requirement_keys = []

    if not isinstance(supersede_requirement_keys, list):
        raise ValueError("Superseded requirement keys must be a list.")

    def validate_unique_keys(items, field_name, collection_name):
        keys = []

        for item in items:
            if not isinstance(item, dict):
                raise ValueError(
                    f"Every item in {collection_name} must be a dictionary."
                )

            key = item.get(field_name)

            if not isinstance(key, str) or not key.strip():
                raise ValueError(
                    f"Every {collection_name} item requires "
                    f"a non-empty {field_name}."
                )

            keys.append(key.strip())

        if len(keys) != len(set(keys)):
            raise ValueError(
                f"Duplicate {field_name} found in {collection_name}."
            )

        return set(keys)

    requirement_keys = validate_unique_keys(
        requirements,
        "requirement_key",
        "requirements",
    )

    question_keys = validate_unique_keys(
        questions,
        "question_key",
        "questions",
    )

    supersede_keys = set()

    for key in supersede_requirement_keys:
        if not isinstance(key, str) or not key.strip():
            raise ValueError(
                "Every superseded requirement key must be non-empty."
            )

        supersede_keys.add(key.strip())

    if len(supersede_keys) != len(supersede_requirement_keys):
        raise ValueError("Duplicate superseded requirement keys found.")

    if requirement_keys.intersection(supersede_keys):
        raise ValueError(
            "A requirement cannot be active in the package "
            "and explicitly superseded at the same time."
        )

    # Validate all requirement fields before opening the transaction.
    for item in requirements:
        if item.get("requirement_type") not in ALLOWED_REQUIREMENT_TYPES:
            raise ValueError(
                f"Invalid requirement type for "
                f"{item['requirement_key']}."
            )

        if item.get("classification") not in ALLOWED_CLASSIFICATIONS:
            raise ValueError(
                f"Invalid classification for "
                f"{item['requirement_key']}."
            )

        description = item.get("description")

        if not isinstance(description, str) or not description.strip():
            raise ValueError(
                f"Description is required for {item['requirement_key']}."
            )

        source = item.get("source")

        if source is not None and not isinstance(source, str):
            raise ValueError(
                f"Source must be text for {item['requirement_key']}."
            )

    # Validate all question fields before opening the transaction.
    for item in questions:
        question = item.get("question")

        if not isinstance(question, str) or not question.strip():
            raise ValueError(
                f"Question text is required for {item['question_key']}."
            )

        importance = item.get("importance", "ESSENTIAL")

        if importance not in ALLOWED_IMPORTANCE:
            raise ValueError(
                f"Invalid importance for {item['question_key']}."
            )

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        feature = connection.execute(
            "SELECT id FROM features WHERE id = ?",
            (feature_id,),
        ).fetchone()

        if feature is None:
            raise ValueError(f"Feature not found: {feature_id}")

        inserted_requirements = []
        updated_requirements = []
        inserted_questions = []
        updated_questions = []

        # Insert or update requirements by their stable keys.
        for item in requirements:
            key = item["requirement_key"].strip()
            requirement_type = item["requirement_type"]
            classification = item["classification"]
            description = item["description"].strip()
            source = item.get("source")

            if source is not None:
                source = source.strip() or None

            existing = connection.execute(
                """
                SELECT id, status
                FROM requirements
                WHERE feature_id = ?
                  AND requirement_key = ?
                """,
                (feature_id, key),
            ).fetchone()

            if existing and existing["status"] == "SUPERSEDED":
                raise ValueError(
                    f"Cannot update superseded requirement '{key}'. "
                    "Create a new requirement key instead."
                )

            if existing:
                connection.execute(
                    """
                    UPDATE requirements
                    SET requirement_type = ?,
                        classification = ?,
                        description = ?,
                        source = ?,
                        status = 'ACTIVE'
                    WHERE id = ?
                    """,
                    (
                        requirement_type,
                        classification,
                        description,
                        source,
                        existing["id"],
                    ),
                )

                updated_requirements.append(key)

            else:
                connection.execute(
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
                        key,
                        requirement_type,
                        classification,
                        description,
                        source,
                    ),
                )

                inserted_requirements.append(key)

        # Supersede only explicitly identified requirements.
        for key in sorted(supersede_keys):
            cursor = connection.execute(
                """
                UPDATE requirements
                SET status = 'SUPERSEDED'
                WHERE feature_id = ?
                  AND requirement_key = ?
                  AND status = 'ACTIVE'
                """,
                (feature_id, key),
            )

            if cursor.rowcount == 0:
                raise ValueError(
                    f"Cannot supersede requirement '{key}': "
                    "active requirement not found."
                )

        # Insert or update questions without changing their statuses
        # or deleting their answer history.
        for item in questions:
            key = item["question_key"].strip()
            question_text = item["question"].strip()
            importance = item.get("importance", "ESSENTIAL")

            existing = connection.execute(
                """
                SELECT id
                FROM open_questions
                WHERE feature_id = ?
                  AND question_key = ?
                """,
                (feature_id, key),
            ).fetchone()

            if existing:
                connection.execute(
                    """
                    UPDATE open_questions
                    SET question = ?,
                        importance = ?,
                        updated_at = strftime(
                            '%Y-%m-%dT%H:%M:%fZ', 'now'
                        )
                    WHERE id = ?
                    """,
                    (
                        question_text,
                        importance,
                        existing["id"],
                    ),
                )

                updated_questions.append(key)

            else:
                connection.execute(
                    """
                    INSERT INTO open_questions (
                        feature_id,
                        question_key,
                        question,
                        importance
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        feature_id,
                        key,
                        question_text,
                        importance,
                    ),
                )

                inserted_questions.append(key)

        # Create the next SRS version as DRAFT.
        if "SRS" not in ALLOWED_DOCUMENT_TYPES:
            raise ValueError("SRS is not an allowed document type.")

        version_row = connection.execute(
            """
            SELECT COALESCE(MAX(version), 0) + 1 AS next_version
            FROM documents
            WHERE feature_id = ?
              AND document_type = 'SRS'
            """,
            (feature_id,),
        ).fetchone()

        next_version = version_row["next_version"]

        document_cursor = connection.execute(
            """
            INSERT INTO documents (
                feature_id,
                document_type,
                version,
                content,
                created_by
            )
            VALUES (?, 'SRS', ?, ?, ?)
            """,
            (
                feature_id,
                next_version,
                srs_content.strip(),
                created_by.strip(),
            ),
        )

        document_id = document_cursor.lastrowid

        connection.commit()

        return {
            "success": True,
            "feature_id": feature_id,
            "document_id": document_id,
            "document_type": "SRS",
            "document_version": next_version,
            "document_status": "DRAFT",
            "inserted_requirements": inserted_requirements,
            "updated_requirements": updated_requirements,
            "superseded_requirements": sorted(supersede_keys),
            "inserted_questions": inserted_questions,
            "updated_questions": updated_questions,
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
