from typing import Optional

from database.db import get_connection


ALLOWED_RUN_STATUSES = {
    "STARTED",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
}


def start_agent_run(
    feature_id: int,
    agent_name: str,
    input_summary: Optional[str] = None,
) -> int:
    if not isinstance(feature_id, int) or feature_id <= 0:
        raise ValueError("A valid feature ID is required")

    if not isinstance(agent_name, str) or not agent_name.strip():
        raise ValueError("Agent name is required")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO agent_runs (
                feature_id,
                agent_name,
                input_summary,
                status
            )
            VALUES (?, ?, ?, 'STARTED')
            """,
            (
                feature_id,
                agent_name.strip(),
                input_summary.strip() if input_summary else None,
            ),
        )

        connection.commit()
        return cursor.lastrowid

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def complete_agent_run(
    run_id: int,
    output_content: str,
) -> bool:
    if not isinstance(output_content, str) or not output_content.strip():
        raise ValueError("Agent output is required")

    return _update_run(
        run_id,
        "COMPLETED",
        output_content=output_content.strip(),
    )


def fail_agent_run(
    run_id: int,
    error_message: str,
) -> bool:
    if not isinstance(error_message, str) or not error_message.strip():
        raise ValueError("Error message is required")

    return _update_run(
        run_id,
        "FAILED",
        error_message=error_message.strip(),
    )


def cancel_agent_run(run_id: int) -> bool:
    return _update_run(run_id, "CANCELLED")


def _update_run(
    run_id: int,
    new_status: str,
    output_content: Optional[str] = None,
    error_message: Optional[str] = None,
) -> bool:
    if not isinstance(run_id, int) or run_id <= 0:
        raise ValueError("A valid agent run ID is required")

    if new_status not in ALLOWED_RUN_STATUSES - {"STARTED"}:
        raise ValueError("Invalid terminal run status")

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE agent_runs
            SET
                status = ?,
                output_content = ?,
                error_message = ?,
                completed_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
            WHERE id = ? AND status = 'STARTED'
            """,
            (
                new_status,
                output_content,
                error_message,
                run_id,
            ),
        )

        connection.commit()
        return cursor.rowcount == 1

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_agent_run(run_id: int) -> Optional[dict]:
    connection = get_connection()

    try:
        row = connection.execute(
            "SELECT * FROM agent_runs WHERE id = ?",
            (run_id,),
        ).fetchone()

        return dict(row) if row else None

    finally:
        connection.close()


def get_agent_runs(
    feature_id: int,
    agent_name: Optional[str] = None,
) -> list[dict]:
    connection = get_connection()

    try:
        if agent_name:
            rows = connection.execute(
                """
                SELECT * FROM agent_runs
                WHERE feature_id = ? AND agent_name = ?
                ORDER BY started_at DESC, id DESC
                """,
                (feature_id, agent_name),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT * FROM agent_runs
                WHERE feature_id = ?
                ORDER BY started_at DESC, id DESC
                """,
                (feature_id,),
            ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()
