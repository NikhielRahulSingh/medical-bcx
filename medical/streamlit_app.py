"""
Streamlit chat interface for the medical agent.

Mirrors the CLI in ``main.py`` (username/role prompt, per-thread
conversation via the LangGraph checkpointer) but adds:
  - A sidebar to pick username / role / approval password.
  - Expandable panels per turn showing tool calls and their governance
    result (allow / deny / require-approval), for demoing the policy
    toolkit.

IMPORTANT: ``medical/tools/patient/sql_tool.py`` reads ``USER_ROLE`` from
the environment and builds its governed tool *at module import time*.
Once a module is imported, Python caches it in ``sys.modules`` — simply
changing the env var again later has no effect on the already-built
governed tool. To make the role selector actually work, this app
explicitly reloads the module chain (``sql_tool`` -> ``medical.tools.patient``
-> ``medical.agent``) whenever the selected role changes, and rebuilds the
agent from the freshly reloaded ``medical.agent`` module.

Known limitation: because the role binding is process-global (env var +
``sys.modules`` cache), this reload approach is only safe for one active
browser session at a time. Concurrent sessions with different roles could
race with each other.
"""

import importlib
import os
import sys
import uuid
from pathlib import Path

import streamlit as st

# Streamlit puts the script's own directory (medical/) on sys.path, not the
# repo root, so the `medical` package itself wouldn't otherwise be
# importable. Add the repo root explicitly.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# medical.tools.patient.sql_tool raises at import time if USER_ROLE isn't
# set yet, so seed a placeholder before the very first import below. The
# sidebar's role selection immediately overrides this via _activate_role().
os.environ.setdefault("USER_ROLE", "nurse")

# NOTE: fetched via importlib.import_module (a sys.modules lookup by
# string name) rather than `import medical.tools.patient.sql_tool as x`.
# The latter binds `x` via *attribute traversal* (medical.tools.patient.sql_tool),
# but medical/tools/patient/__init__.py does `from .sql_tool import sql_tool`,
# which overwrites the package's `sql_tool` attribute with the StructuredTool
# instance instead of the submodule — attribute traversal would then resolve
# to that tool instance, not the module, breaking importlib.reload().
sql_tool_mod = importlib.import_module("medical.tools.patient.sql_tool")
patient_pkg = importlib.import_module("medical.tools.patient")
agent_mod = importlib.import_module("medical.agent")

st.set_page_config(page_title="Medical Agent", page_icon="🩺")


def _activate_role(role: str):
    """
    Rebind the governed sql_tool to ``role`` by reloading the module chain
    it was originally imported through, then return a freshly built
    ``(agent, AgentContext)`` pair.
    """
    os.environ["USER_ROLE"] = role

    importlib.reload(sql_tool_mod)
    importlib.reload(patient_pkg)
    importlib.reload(agent_mod)

    return agent_mod.agent, agent_mod.AgentContext


def _reset_conversation():
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.messages = []


# --------------------------------------------------------------------
# Session state defaults
# --------------------------------------------------------------------

if "active_role" not in st.session_state:
    st.session_state.active_role = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

# --------------------------------------------------------------------
# Sidebar
# --------------------------------------------------------------------

with st.sidebar:
    st.header("Session")
    username = st.text_input("Username", value="demo-user")
    role = st.selectbox("Role", ["admin", "doctor", "nurse"])
    approval_password = st.text_input(
        "Approval password (optional)",
        type="password",
        help=(
            "Only needed when asking the agent to update a field outside "
            "your role's normal scope. Sent along with your next message."
        ),
    )
    if st.button("New conversation"):
        _reset_conversation()
        st.rerun()

# Rebuild the agent whenever the role changes (or on first run).
if st.session_state.active_role != role:
    st.session_state.agent, st.session_state.AgentContext = _activate_role(role)
    st.session_state.active_role = role
    _reset_conversation()
    st.toast(f"Now acting as {role}")

agent = st.session_state.agent
AgentContext = st.session_state.AgentContext

st.title("🩺 Medical Agent")
st.caption(f"Acting as **{username}** with role **{role}**")

# --------------------------------------------------------------------
# Render conversation history
# --------------------------------------------------------------------

pending_tool_calls: dict[str, dict] = {}

for message in st.session_state.messages:
    msg_type = getattr(message, "type", None)

    if msg_type == "human":
        st.chat_message("user").write(message.content)

    elif msg_type == "ai":
        tool_calls = getattr(message, "tool_calls", None) or []
        with st.chat_message("assistant"):
            if message.content:
                st.write(message.content)
            for call in tool_calls:
                expander = st.expander(f"Tool call: {call['name']}")
                expander.json(call.get("args", {}))
                pending_tool_calls[call["id"]] = expander

    elif msg_type == "tool":
        expander = pending_tool_calls.get(getattr(message, "tool_call_id", None))
        if expander is not None:
            expander.markdown("**Result:**")
            expander.write(message.content)

# --------------------------------------------------------------------
# New message input
# --------------------------------------------------------------------

user_input = st.chat_input("Ask about a patient record...")

if user_input:
    context = AgentContext(username=username, role=role)

    outgoing_text = user_input
    if approval_password:
        outgoing_text += f"\n\n[approval_password: {approval_password}]"

    st.chat_message("user").write(user_input)

    try:
        with st.spinner("Thinking..."):
            response = agent.invoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": outgoing_text,
                        }
                    ]
                },
                config={
                    "configurable": {
                        "thread_id": st.session_state.thread_id,
                        "user": context.model_dump(),
                    }
                },
            )

        st.session_state.messages = response["messages"]
        st.rerun()

    except Exception as e:
        st.error(f"Error: {e}")
