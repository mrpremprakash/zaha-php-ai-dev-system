from google.adk.agents import LlmAgent
from google.adk.models.google_llm import Gemini

root_agent = LlmAgent(
    name="gemini_smoke_test",
    model=Gemini(
        model="gemini-3.5-flash-lite",
        use_interactions_api=True,
    ),
    description="Tests Gemini connectivity through Google ADK",
    instruction="You are a connectivity test agent. "
                "Reply briefly and clearly.",
)