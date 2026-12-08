import re

from google.adk.tools import ToolContext

from database.features import get_feature_by_key, create_feature
from database.documents import (
    get_documents,
    get_document,
    create_document,
)
from database.requirements import get_requirements
from database.questions import get_questions, get_question_answers
from database.approvals import get_approval, record_approval
from database.agent_runs import get_agent_runs, start_agent_run
from database.events import get_events
from database.workflow import check_planning_readiness
from database.requirements_persistence import persist_requirements_package


def get_feature_workflow_state(feature_key: str) -> dict:
    """
    Retrieve the complete persisted workflow state for a feature.

    This is a strictly read-only tool.
    It does not modify documents, approvals, requirements,
    questions, feature status, or workflow history.
    """

    if not isinstance(feature_key, str) or not feature_key.strip():
        return {
            "success": False,
            "error": "A valid feature key is required.",
        }

    feature = get_feature_by_key(feature_key.strip())

    if feature is None:
        return {
            "success": False,
            "error": f"Feature not found: {feature_key}",
        }

    feature_id = feature["id"]

    documents = get_documents(feature_id)

    for document in documents:
        document["approval"] = get_approval(document["id"])

    questions = get_questions(feature_id)

    for question in questions:
        question["answers"] = get_question_answers(question["id"])

    return {
        "success": True,
        "feature": feature,
        "documents": documents,
        "requirements": get_requirements(feature_id),
        "questions": questions,
        "agent_runs": get_agent_runs(feature_id),
        "workflow_events": get_events(feature_id),
        "planning_readiness": check_planning_readiness(feature_id),
    }


def _start_manager_execution(
    feature_id: int,
    tool_context: ToolContext,
) -> dict:
    """Start one Manager execution per ADK invocation."""

    state_key = f"manager_run_id:{tool_context.invocation_id}"

    existing_run_id = tool_context.state.get(state_key)

    if existing_run_id is not None:
        return {
            "success": True,
            "run_id": existing_run_id,
            "message": "Manager execution is already being tracked.",
        }

    run_id = start_agent_run(
        feature_id=feature_id,
        agent_name="manager_agent",
        input_summary="Manager workflow execution",
    )

    tool_context.state[state_key] = run_id

    return {
        "success": True,
        "run_id": run_id,
        "message": "Manager execution tracking started.",
    }


def start_existing_feature_execution(
    feature_key: str,
    tool_context: ToolContext,
) -> dict:
    """Start tracking an existing feature."""

    if not isinstance(feature_key, str) or not feature_key.strip():
        return {"success": False, "error": "A valid feature key is required."}

    feature = get_feature_by_key(feature_key.strip())

    if feature is None:
        return {
            "success": False,
            "error": f"Feature not found: {feature_key}",
        }

    return _start_manager_execution(feature["id"], tool_context)


def register_new_feature(
    feature_key: str,
    title: str,
    description: str,
    tool_context: ToolContext,
) -> dict:
    """Register a new feature and start Manager execution tracking."""

    if get_feature_by_key(feature_key):
        return {
            "success": False,
            "error": f"Feature key already exists: {feature_key}",
        }

    try:
        feature_id = create_feature(
            feature_key=feature_key,
            title=title,
            description=description,
        )
    except Exception as exc:
        return {
            "success": False,
            "error": f"Feature registration failed: {exc}",
        }

    try:
        tracking = _start_manager_execution(feature_id, tool_context)
    except Exception as exc:
        return {
            "success": False,
            "feature_created": True,
            "feature_id": feature_id,
            "error": f"Feature created, but execution tracking failed: {exc}",
        }

    return {
        "success": True,
        "feature_id": feature_id,
        "feature_key": feature_key,
        "status": "NEW",
        "tracking": tracking,
    }

def persist_feature_requirements(
    feature_key: str,
    requirements: list[dict],
    questions: list[dict],
    srs_content: str,
    supersede_requirement_keys: list[str] | None = None,
) -> dict:
    """
    Validate and persist a Requirements Analyst package.

    The feature ID is resolved internally from the feature key.
    Persisting the SRS never approves it.
    """

    if not isinstance(feature_key, str) or not feature_key.strip():
        return {
            "success": False,
            "error": "A valid feature key is required.",
        }

    feature = get_feature_by_key(feature_key.strip())

    if feature is None:
        return {
            "success": False,
            "error": f"Feature not found: {feature_key}",
        }

    if not isinstance(requirements, list):
        return {
            "success": False,
            "error": "Requirements must be a list.",
        }

    if not isinstance(questions, list):
        return {
            "success": False,
            "error": "Questions must be a list.",
        }

    if not isinstance(srs_content, str) or not srs_content.strip():
        return {
            "success": False,
            "error": "Non-empty SRS content is required.",
        }

    if supersede_requirement_keys is None:
        supersede_requirement_keys = []

    if not isinstance(supersede_requirement_keys, list):
        return {
            "success": False,
            "error": "Supersede keys must be a list.",
        }

    requirement_keys = set()

    for item in requirements:
        if not isinstance(item, dict):
            return {
                "success": False,
                "error": "Every requirement must be an object.",
            }

        if set(item) - {
            "requirement_key",
            "requirement_type",
            "classification",
            "description",
            "source",
        }:
            return {
                "success": False,
                "error": "A requirement contains unsupported fields.",
            }

        key = item.get("requirement_key")

        if not isinstance(key, str) or not re.fullmatch(r"FR-\d{3}", key):
            return {
                "success": False,
                "error": "Every requirement key must use FR-NNN format.",
            }

        if key in requirement_keys:
            return {
                "success": False,
                "error": f"Duplicate requirement key: {key}",
            }

        requirement_keys.add(key)

        if item.get("classification") != "CONFIRMED":
            return {
                "success": False,
                "error": (
                    f"Requirement {key} is not classified as CONFIRMED."
                ),
            }

    question_keys = set()

    for item in questions:
        if not isinstance(item, dict):
            return {
                "success": False,
                "error": "Every question must be an object.",
            }

        if set(item) - {
            "question_key",
            "question",
            "importance",
        }:
            return {
                "success": False,
                "error": "A question contains unsupported fields.",
            }

        key = item.get("question_key")

        if not isinstance(key, str) or not re.fullmatch(r"OQ-\d{3}", key):
            return {
                "success": False,
                "error": "Every question key must use OQ-NNN format.",
            }

        if key in question_keys:
            return {
                "success": False,
                "error": f"Duplicate question key: {key}",
            }

        question_keys.add(key)

    for key in supersede_requirement_keys:
        if not isinstance(key, str) or not re.fullmatch(r"FR-\d{3}", key):
            return {
                "success": False,
                "error": "Every supersede key must use FR-NNN format.",
            }

    if len(set(supersede_requirement_keys)) != len(
        supersede_requirement_keys
    ):
        return {
            "success": False,
            "error": "Duplicate supersede keys are not allowed.",
        }

    try:
        result = persist_requirements_package(
            feature_id=feature["id"],
            requirements=requirements,
            questions=questions,
            srs_content=srs_content,
            created_by="requirements_analyst_agent",
            supersede_requirement_keys=supersede_requirement_keys,
        )

        return result

    except Exception as exc:
        return {
            "success": False,
            "error": f"Requirements persistence failed: {exc}",
        }

def approve_feature_document(
    feature_key: str,
    document_id: int,
    decision: str,
    approved_by: str,
    comments: str | None = None,
) -> dict:
    """
    Record an explicit human approval or rejection
    for a document belonging to the specified feature.
    """

    if not isinstance(feature_key, str) or not feature_key.strip():
        return {"success": False, "error": "A valid feature key is required."}

    if not isinstance(document_id, int) or isinstance(document_id, bool) or document_id <= 0:
        return {"success": False, "error": "A valid document ID is required."}

    feature = get_feature_by_key(feature_key.strip())
    if feature is None:
        return {"success": False, "error": f"Feature not found: {feature_key}"}

    document = get_document(document_id)
    if document is None:
        return {"success": False, "error": f"Document not found: {document_id}"}

    if document["feature_id"] != feature["id"]:
        return {
            "success": False,
            "error": "The document does not belong to the specified feature.",
        }

    if document["document_type"] not in {"SRS", "CODEBASE_REPORT", "IMPLEMENTATION_PLAN"}:
        return {"success": False, "error": "Unsupported document type."}

    if document["status"] != "DRAFT":
        return {
            "success": False,
            "error": "Only DRAFT documents can receive an approval decision.",
        }

    if decision not in {"APPROVED", "REJECTED"}:
        return {
            "success": False,
            "error": "Decision must be APPROVED or REJECTED.",
        }

    if not isinstance(approved_by, str) or not approved_by.strip():
        return {"success": False, "error": "Approver identity is required."}

    existing = get_approval(document_id)
    if existing is not None:
        return {
            "success": False,
            "error": "A decision already exists for this document.",
        }

    try:
        approval_id = record_approval(
            document_id=document_id,
            decision=decision,
            approved_by=approved_by,
            comments=comments,
        )

        return {
            "success": True,
            "approval_id": approval_id,
            "feature_key": feature_key.strip(),
            "document_id": document_id,
            "document_type": document["document_type"],
            "document_version": document["version"],
            "decision": decision,
            "document_status": decision,
        }

    except Exception as exc:
        return {
            "success": False,
            "error": f"Approval recording failed: {exc}",
        }

def persist_feature_document(
    feature_key: str,
    document_type: str,
    content: str,
    created_by: str,
) -> dict:
    """
    Persist a feature document as DRAFT.
    This tool never approves or rejects a document.
    """

    if not isinstance(feature_key, str) or not feature_key.strip():
        return {"success": False, "error": "A valid feature key is required."}

    if document_type not in {"CODEBASE_REPORT", "IMPLEMENTATION_PLAN"}:
        return {
            "success": False,
            "error": "Document type must be CODEBASE_REPORT or IMPLEMENTATION_PLAN.",
        }

    if not isinstance(content, str) or not content.strip():
        return {"success": False, "error": "Document content is required."}

    if not isinstance(created_by, str) or not created_by.strip():
        return {"success": False, "error": "Creator identity is required."}

    feature = get_feature_by_key(feature_key.strip())
    if feature is None:
        return {"success": False, "error": f"Feature not found: {feature_key}"}

    try:
        document_id = create_document(
            feature_id=feature["id"],
            document_type=document_type,
            content=content,
            created_by=created_by.strip(),
        )

        document = get_document(document_id)
        if document is None:
            return {
                "success": False,
                "error": "Document creation returned an ID, but verification failed.",
                "document_id": document_id,
            }

        return {
            "success": True,
            "feature_key": feature_key.strip(),
            "document_id": document_id,
            "document_type": document["document_type"],
            "document_version": document["version"],
            "document_status": document["status"],
            "created_by": document["created_by"],
        }

    except Exception as exc:
        return {
            "success": False,
            "error": f"Document persistence failed: {exc}",
        }