from database.db import get_connection
from database.features import get_feature
from database.questions import get_questions


REQUIRED_APPROVED_DOCUMENTS = {
    "SRS",
    "CODEBASE_REPORT",
}


def check_planning_readiness(feature_id: int) -> dict:
    """
    Check whether a feature satisfies planning prerequisites.

    Each required document must:
    - Have APPROVED status.
    - Have a corresponding approval record.
    - Have an APPROVED decision.
    - Have actor_type HUMAN.

    No essential questions may remain OPEN.
    """

    feature = get_feature(feature_id)

    if feature is None:
        raise ValueError(f"Feature not found: {feature_id}")

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT
                d.id,
                d.document_type,
                d.status,
                a.decision,
                a.actor_type,
                a.approved_by
            FROM documents d
            LEFT JOIN approvals a
                ON a.document_id = d.id
            WHERE d.feature_id = ?
              AND d.document_type IN ('SRS', 'CODEBASE_REPORT')
            ORDER BY d.version DESC, a.id DESC
            """,
            (feature_id,),
        ).fetchall()

    finally:
        connection.close()

    approved_types = set()
    invalid_documents = []

    latest_documents = {}

    for row in rows:
        document_type = row["document_type"]

        if document_type not in latest_documents:
            latest_documents[document_type] = row

    for document_type in REQUIRED_APPROVED_DOCUMENTS:
        document = latest_documents.get(document_type)

        if document is None:
            continue

        valid_approval = (
            document["status"] == "APPROVED"
            and document["decision"] == "APPROVED"
            and document["actor_type"] == "HUMAN"
            and bool(document["approved_by"])
        )

        if valid_approval:
            approved_types.add(document_type)
        else:
            invalid_documents.append(document_type)

    missing_documents = sorted(
        REQUIRED_APPROVED_DOCUMENTS - approved_types
    )

    questions = get_questions(feature_id, status="OPEN")

    open_essential_questions = [
        {
            "id": question["id"],
            "question_key": question["question_key"],
            "question": question["question"],
        }
        for question in questions
        if question["importance"] == "ESSENTIAL"
    ]

    reasons = []

    if missing_documents:
        reasons.append(
            "Missing valid human-approved documents: "
            + ", ".join(missing_documents)
        )

    if open_essential_questions:
        reasons.append(
            f"{len(open_essential_questions)} essential question(s) remain open."
        )

    return {
        "feature_id": feature_id,
        "feature_key": feature["feature_key"],
        "status": "READY" if not reasons else "BLOCKED",
        "ready": not reasons,
        "missing_documents": missing_documents,
        "invalid_documents": sorted(invalid_documents),
        "open_essential_questions": open_essential_questions,
        "reasons": reasons,
    }
