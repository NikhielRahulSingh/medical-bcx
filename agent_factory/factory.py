from collections.abc import Sequence
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI

from agent_factory.middleware import SHARED_MIDDLEWARE

from pathlib import Path
from dotenv import load_dotenv

# Path to the .env file inside agent_factory
env_path = Path(__file__).parent / ".env"

load_dotenv(env_path)
import os

def _get_openai_model(model_name: str = "gpt-4", temperature: float = 0.0) -> BaseChatModel:
    """
    Returns an instance of the OpenAI chat model with the specified parameters.
    
    Args:
        model_name: The name of the OpenAI model to use (default is "gpt-4").
        temperature: Sampling temperature to use (default is 0.0)
        
    Returns:
        An instance of BaseChatModel configured with the specified parameters.
    """
    github_token = os.getenv("GITHUB_TOKEN")
    if github_token:
        # Map generic gpt-4 to a model name available in GitHub Models Marketplace (e.g. gpt-4o-mini or gpt-4o)
        mapped_model = "gpt-4o-mini" if model_name in ("gpt-4", "gpt-3.5-turbo") else model_name
        return ChatOpenAI(
            model_name=mapped_model,
            temperature=temperature,
            api_key=github_token,
            base_url="https://models.inference.ai.azure.com",
        )

    return ChatOpenAI(
        model_name=model_name,
        temperature=temperature,
    )

def build_agent(
        *,
        tools:Sequence[BaseTool],
        system_prompt:str,
        extra_middleware:Sequence[Any]=(),
        **kwargs:Any
):
    """
    Args:
        tools: Tools available to agent
        system_prompt: System prompt for the Agent
        extra_middleware: Agent specific middleware applied after shared middleware
        **kwargs: Forwarded to ``create_agent`` (e.g. ``response_format``)
    """
    middleware = [*SHARED_MIDDLEWARE,*extra_middleware]
    agent = create_agent(
        model=_get_openai_model(),
        tools=list(tools),
        system_prompt=system_prompt,
        middleware=middleware,
        **kwargs,
    )

    return agent