
from database.agent_runs import (
    complete_agent_run,
    fail_agent_run,
)


def _get_manager_run_key(context) -> str:
    return f"manager_run_id:{context.invocation_id}"


def _get_manager_final_output(context) -> str:
    """Extract the final user-facing response from the Manager."""

    responses = []

    for event in context.session.events:
        if event.invocation_id != context.invocation_id:
            continue

        if event.author != "manager_agent":
            continue

        if not event.is_final_response():
            continue

        content = event.content

        if content and content.parts:
            text = "\n".join(
                part.text
                for part in content.parts
                if getattr(part, "text", None)
            )

            if text.strip():
                responses.append(text)

    if responses:
        return responses[-1][:10000]

    # Fallback if no final Manager event is available.
    output = context.output

    if output is not None:
        return str(output)[:10000]

    return "Manager execution completed without a captured final response."


def after_manager_execution(context) -> None:
    """Mark the Manager execution as completed or failed."""

    state_key = _get_manager_run_key(context)
    run_id = context.state.get(state_key)

    if run_id is None:
        return

    error = context.error

    if error is not None:
        fail_agent_run(
            run_id=run_id,
            error_message=str(error)[:2000],
        )
    else:
        output_content = _get_manager_final_output(context)

        complete_agent_run(
            run_id=run_id,
            output_content=output_content,
        )

    context.state[state_key] = None


def on_manager_model_error(context, request, error):
    """Record a model error immediately."""

    state_key = _get_manager_run_key(context)
    run_id = context.state.get(state_key)

    if run_id is not None:
        fail_agent_run(
            run_id=run_id,
            error_message=str(error)[:2000],
        )

    return None
