from pathlib import Path
import os
import re

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from medical.db.connection import get_connection
from agentmesh.governance import govern
from agentmesh.governance.approval import ApprovalDecision, CallbackApproval


ROOT = Path(__file__).resolve().parents[2]
INIT_SQL = (ROOT / "init.sql").read_text(encoding="utf-8")


class SQLToolInput(BaseModel):
    sql: str = Field(
        ...,
        description="The SQL statement to execute."
    )
    approval_password: str | None = Field(
        default=None,
        description=(
            "Only required when updating a field outside your role's normal "
            "scope (e.g. an admin updating a medical field, or a doctor "
            "updating a non-medical field). Provide the other role's "
            "approval password to authorize the change."
        ),
    )


# NOTE: hardcoded/shared passwords are a weak, insecure approximation of a
# real approval workflow (no per-person identity, no expiry, no rate
# limiting, plaintext comparison, no separation of duties). This exists
# only to demonstrate wiring an ApprovalHandler into govern(); replace with
# real authenticated approvers (e.g. CallbackApproval hitting an
# identity-verified endpoint) before using this anywhere near production
# data.
_APPROVER_PASSWORDS = {
    "medical-admin": os.getenv("MEDICAL_ADMIN_APPROVAL_PASSWORD", "admin123"),
    "doctor": os.getenv("DOCTOR_APPROVAL_PASSWORD", "doctor123"),
}


def _password_approval(request) -> ApprovalDecision:
    """
    Approve a require_approval decision if the caller supplied the
    password belonging to one of the rule's required approvers.
    """
    provided = (request.context.get("approval") or {}).get("password")

    for approver in request.approvers:
        expected = _APPROVER_PASSWORDS.get(approver)
        if expected and provided == expected:
            return ApprovalDecision(
                approved=True,
                approver=approver,
                reason=f"Approval password verified for '{approver}'",
            )

    return ApprovalDecision(
        approved=False,
        approver="system:auto-reject",
        reason="Missing or incorrect approval password",
    )


# Schema classification of `patients` columns (see medical/init.sql).
# This is pure data-model metadata, not authorization logic — the actual
# allow/deny/require_approval decisions for each role live entirely in the
# policy YAML files under medical/tools/patient/policy/.
_MEDICAL_FIELDS = {
    "blood_type",
    "allergies",
    "chronic_conditions",
    "current_medications",
    "height_cm",
    "weight_kg",
}

_NON_MEDICAL_FIELDS = {
    "first_name",
    "last_name",
    "date_of_birth",
    "gender",
    "national_id",
    "phone",
    "email",
    "address",
    "emergency_contact_name",
    "emergency_contact_phone",
    "insurance_provider",
    "insurance_number",
    "ai_processing_consent",
}

# Columns that are neither medical nor sensitive PII (primary key / audit
# metadata). Always safe to include when expanding `SELECT *` for a role
# that's restricted to non-medical fields.
_ID_META_FIELDS = {
    "patient_id",
    "created_at",
}


def _any_field_touched(items: list[str], field_set: set[str]) -> bool:
    """
    Check whether any of ``items`` (bare column names or larger SQL
    expressions like ``MAX(height_cm)``) reference a column in
    ``field_set``. Tries an exact bare-name match first (fast path for the
    common case), then falls back to a whole-word regex search so columns
    wrapped in function calls or aliases are still detected.
    """
    for item in items:
        bare = item.strip().strip('"').lower()
        if bare in field_set:
            return True
        if any(re.search(rf"\b{re.escape(f)}\b", item, re.IGNORECASE) for f in field_set):
            return True
    return False


def _extract_updated_fields(sql: str) -> list[str]:
    """
    Purely mechanical extraction of the column names assigned in an
    ``UPDATE ... SET ...`` statement. Contains no authorization logic —
    it only exposes which columns were touched so policy YAML files can
    reason about them. This is a simple heuristic parser (splits the SET
    clause on commas) and is not a full SQL parser.
    """
    match = re.search(r"\bSET\b(.*?)(\bWHERE\b|$)", sql, re.IGNORECASE | re.DOTALL)
    if not match:
        return []

    set_clause = match.group(1)
    return [
        assignment.split("=", 1)[0].strip().strip('"').lower()
        for assignment in set_clause.split(",")
        if "=" in assignment
    ]


def _extract_selected_fields(sql: str) -> list[str]:
    """
    Purely mechanical extraction of the column list in a
    ``SELECT <columns> FROM ...`` statement. Contains no authorization
    logic — it only exposes which columns were requested so policy YAML
    files (and ``_rewrite_admin_select`` below) can reason about them.
    This is a simple heuristic parser (splits the column clause on commas)
    and is not a full SQL parser.

    A wildcard ``SELECT *`` returns the full set of known column names
    (medical + non-medical + id/meta) since the actual columns returned
    can't be determined without knowing the table schema at parse time —
    this deliberately makes ``touches_medical_field`` true for wildcard
    selects so callers fail closed.
    """
    match = re.match(
        r"^SELECT\s+(?:DISTINCT\s+)?(.*?)\sFROM\s", sql.strip(), re.IGNORECASE | re.DOTALL
    )
    if not match:
        return []

    columns_clause = match.group(1).strip()
    if columns_clause == "*":
        return list(_MEDICAL_FIELDS | _NON_MEDICAL_FIELDS | _ID_META_FIELDS)

    return [col.strip() for col in columns_clause.split(",") if col.strip()]


def _rewrite_admin_select(sql: str) -> str | None:
    """
    Strip medical columns out of a ``SELECT`` statement's column list so
    the admin role can never receive medical data in query results.

    ``SELECT *`` is expanded into the explicit non-medical + id/meta
    column list. An explicit column list has any medical columns silently
    dropped, preserving the rest as-is (including aliases/expressions).

    Returns the rewritten SQL, or ``None`` if nothing non-medical remains
    to select (caller should treat that as "nothing safe to return").
    SQL that doesn't match the simple ``SELECT ... FROM ...`` shape this
    parser understands is returned unchanged — ``_classify_sql`` and the
    policy's ``default_action: deny`` are the safety net for anything this
    heuristic can't confidently rewrite.
    """
    match = re.match(
        r"^(SELECT\s+(?:DISTINCT\s+)?)(.*?)(\sFROM\s.*)$",
        sql.strip(),
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return sql

    prefix, columns_clause, rest = match.groups()

    if columns_clause.strip() == "*":
        safe_columns = sorted(_NON_MEDICAL_FIELDS | _ID_META_FIELDS)
    else:
        parts = [col.strip() for col in columns_clause.split(",") if col.strip()]
        safe_columns = [col for col in parts if not _any_field_touched([col], _MEDICAL_FIELDS)]

    if not safe_columns:
        return None

    return f"{prefix}{', '.join(safe_columns)}{rest}"


def _classify_sql(sql: str) -> dict:
    """
    Precompute boolean flags describing the SQL statement for policy
    conditions.

    The installed governance policy evaluator only supports simple
    equality, membership, comparison and boolean-attribute checks — it
    does not support regex method calls like ``.matches()`` or negation.
    SQL statement classification is therefore done here in Python and
    exposed to policies as plain fields under ``tool_args``.
    """
    normalized = sql.strip().upper()
    verb_match = re.match(r"^(\w+)", normalized)
    verb = verb_match.group(1) if verb_match else ""

    if verb == "UPDATE":
        touched_fields = _extract_updated_fields(sql)
    elif verb == "SELECT":
        touched_fields = _extract_selected_fields(sql)
    else:
        touched_fields = []

    touches_medical_field = _any_field_touched(touched_fields, _MEDICAL_FIELDS)
    touches_non_medical_field = _any_field_touched(touched_fields, _NON_MEDICAL_FIELDS)

    return {
        "sql": sql,
        "sql_verb": verb,
        "is_select": verb == "SELECT",
        "is_insert": verb == "INSERT",
        "is_update_patients": bool(re.match(r"^UPDATE\s+PATIENTS\b", normalized)),
        "is_delete": verb == "DELETE",
        "is_crud": verb in ("SELECT", "INSERT", "UPDATE", "DELETE"),
        "is_schema_change": verb in ("DROP", "ALTER", "TRUNCATE", "CREATE"),
        "updated_fields": touched_fields,
        "touches_medical_field": touches_medical_field,
        "touches_non_medical_field": touches_non_medical_field,
        "touches_only_medical_fields": touches_medical_field and not touches_non_medical_field,
        "touches_only_non_medical_fields": touches_non_medical_field and not touches_medical_field,
    }


def _execute_sql(sql: str, **_context):
    """
    Execute a SQL statement against the medical database.

    Accepts and ignores the extra ``action``/``tool_args``/``user`` keyword
    arguments — those exist only to build the governance policy evaluation
    context (see ``governed_sql_tool`` below).
    """

    try:
        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute(sql)

                if cur.description:
                    return cur.fetchall()

                conn.commit()

                return "SQL executed successfully."

    except Exception as e:
        return f"Database error: {e}"


# Load role-specific policy
role = os.getenv("USER_ROLE")

if not role:
    raise RuntimeError("USER_ROLE is not set")


policy_path = (
    Path(__file__).resolve().parent
    / "policy"
    / f"{role}.yaml"
)

_governed_execute_sql = govern(
    _execute_sql,
    policy=str(policy_path),
    approval_handler=CallbackApproval(_password_approval),
)


def governed_sql_tool(sql: str, approval_password: str | None = None):
    """
    Run ``_execute_sql`` through the governance policy engine, passing a
    context the policy YAML files can actually evaluate:
      - ``action.type``       -> the tool being invoked ("sql_tool")
      - ``tool_args.*``       -> the SQL statement plus precomputed booleans
      - ``user.role``         -> the acting user's role
      - ``approval.password`` -> optional password used to satisfy a
        require_approval rule (see ``_password_approval`` above)

    Admins can never view medical fields: before governance/execution, any
    SELECT is rewritten to drop medical columns (see
    ``_rewrite_admin_select``). If nothing non-medical remains to select,
    the query never reaches the governance engine or the database.
    """
    if role == "admin" and _classify_sql(sql)["is_select"]:
        rewritten = _rewrite_admin_select(sql)
        if rewritten is None:
            return (
                "This query only requests medical fields, which "
                "administrators cannot view. Select non-medical fields "
                "instead."
            )
        sql = rewritten

    return _governed_execute_sql(
        sql=sql,
        action={"type": "sql_tool"},
        tool_args=_classify_sql(sql),
        user={"role": role},
        approval={"password": approval_password},
    )


sql_tool = StructuredTool.from_function(
    func=governed_sql_tool,
    name="sql_tool",
    description=f"""
Execute SQL statements against the medical PostgreSQL database.

Use this tool whenever information is required from the database.

Database schema:

{INIT_SQL}
""",
    args_schema=SQLToolInput,
)