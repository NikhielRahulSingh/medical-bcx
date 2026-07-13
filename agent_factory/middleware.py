import logging
import uuid
from pathlib import Path

from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    SummarizationMiddleware,
    ToolCallLimitMiddleware,
    ToolCallRequest,
    ToolRetryMiddleware,
    wrap_tool_call,
)
from langchain_core.messages import ToolMessage


# -------------------------------------------------------------------
# Logging setup
# -------------------------------------------------------------------

SESSION_ID = str(uuid.uuid4())

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

logger = logging.getLogger(f"tool_logger_{SESSION_ID}")
logger.setLevel(logging.INFO)

handler = logging.FileHandler(LOG_DIR / f"{SESSION_ID}.log", encoding="utf-8")
handler.setFormatter(
    logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )
)

logger.addHandler(handler)


# -------------------------------------------------------------------
# Tool logging middleware
# -------------------------------------------------------------------

@wrap_tool_call
def ToolLoggingMiddleware(request: ToolCallRequest, handler):
    logger.info("=" * 80)
    logger.info("Tool: %s", request.tool_call["name"])
    logger.info("Arguments: %s", request.tool_call.get("args"))

    try:
        result = handler(request)

        logger.info("Result:")
        logger.info(result)
        logger.info("=" * 80)

        return result

    except Exception as e:
        logger.exception("Tool execution failed")
        raise

# -------------------------------------------------------------------
# Shared middleware
# -------------------------------------------------------------------

SHARED_MIDDLEWARE = [
    ToolLoggingMiddleware,
    ToolRetryMiddleware(max_retries=2),
    ModelCallLimitMiddleware(run_limit=5, exit_behavior="end"),
    ToolCallLimitMiddleware(run_limit=15, exit_behavior="continue"),
]