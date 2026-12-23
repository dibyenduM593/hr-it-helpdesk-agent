"""MCP server: the only way to reach employee records.

The caller's identity comes from the X-Employee-Id header, which our app sets from the
signed-in user. The model never sees it and cannot change it, so asking the model nicely
to show someone else's data does not work: the check happens here, in code.
"""
import psycopg
from mcp.server.fastmcp import Context, FastMCP
from psycopg.rows import dict_row

from app.config import MCP_DATABASE_URL

mcp = FastMCP("hr-database", host="0.0.0.0", port=9000, stateless_http=True)


def query(sql: str, params: tuple) -> list[dict]:
    with psycopg.connect(MCP_DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchall()


def signed_in_employee(ctx: Context) -> str:
    return ctx.request_context.request.headers.get("x-employee-id", "")


def check_access(ctx: Context, employee_id: str) -> str:
    """People see their own record. HR sees everyone's. Returns the cleaned-up id."""
    employee_id = employee_id.strip().upper()
    caller = query("SELECT employee_id, role FROM employees WHERE employee_id = %s",
                   (signed_in_employee(ctx),))
    if not caller:
        raise ValueError("Access denied: unknown user.")
    if caller[0]["role"] != "hr" and caller[0]["employee_id"] != employee_id:
        raise ValueError("Access denied: you can only see your own records.")
    return employee_id


@mcp.tool()
def get_leave_balance(employee_id: str, ctx: Context) -> list[dict]:
    """Leave days total, used and remaining for one employee, by leave type."""
    employee_id = check_access(ctx, employee_id)
    return query(
        "SELECT leave_type, total_days, used_days, total_days - used_days AS remaining_days "
        "FROM leave_balances WHERE employee_id = %s ORDER BY leave_type",
        (employee_id,),
    )


@mcp.tool()
def get_employee_profile(employee_id: str, ctx: Context) -> list[dict]:
    """Name, department, manager, joining date and contact details for one employee."""
    employee_id = check_access(ctx, employee_id)
    return query(
        "SELECT employee_id, full_name, department, manager_name, joined_on::text, email, phone "
        "FROM employees WHERE employee_id = %s",
        (employee_id,),
    )


@mcp.tool()
def get_assigned_equipment(employee_id: str, ctx: Context) -> list[dict]:
    """Laptops and phones issued to one employee, with asset tags and issue dates."""
    employee_id = check_access(ctx, employee_id)
    return query(
        "SELECT asset_tag, description, issued_on::text FROM assets WHERE employee_id = %s",
        (employee_id,),
    )


@mcp.tool()
def create_ticket(category: str, summary: str, ctx: Context) -> dict:
    """Open a support ticket for the signed-in employee. Category is "HR" or "IT"."""
    employee_id = check_access(ctx, signed_in_employee(ctx))
    category = category.strip().upper()
    if category not in ("HR", "IT"):
        raise ValueError('Category must be "HR" or "IT".')
    [ticket] = query(
        "INSERT INTO tickets (employee_id, category, summary) VALUES (%s, %s, %s) "
        "RETURNING ticket_id, category, summary, status",
        (employee_id, category, summary[:500]),
    )
    return ticket


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
