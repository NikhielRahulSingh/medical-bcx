from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel

from langgraph.checkpoint.memory import InMemorySaver

from agent_factory import build_agent
from medical.tools.patient import PATIENT_TOOLS

load_dotenv()


class AgentContext(BaseModel):
    username: str
    role: Literal["admin", "doctor", "nurse"]


SYSTEM_PROMPT = """
You are a helpful medical assistant.

You have access to tools for managing patient records.

Guidelines:

- Use the available tools whenever information is required from the database.
- Never fabricate patient information.
- Be concise and professional.
"""

memory = InMemorySaver()

agent = build_agent(
    tools=PATIENT_TOOLS,
    system_prompt=SYSTEM_PROMPT,
    checkpointer=memory,
    context_schema=AgentContext,
)