"""Checks who can see what. Needs Postgres and the MCP server running, but no API key."""
import asyncio

import psycopg
import pytest
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.config import AGENT_DATABASE_URL, MCP_DATABASE_URL, MCP_URL


def call(signed_in_as, tool_name, **args):
    async def run():
        client = MultiServerMCPClient({"hr": {
            "transport": "http", "url": MCP_URL, "headers": {"X-Employee-Id": signed_in_as},
        }})
        tools = {t.name: t for t in await client.get_tools()}
        return str(await tools[tool_name].ainvoke(args))
    return asyncio.run(run())


def test_employee_sees_own_balance():
    assert 'remaining_days": 13' in call("E102", "get_leave_balance", employee_id="e102")


def test_hr_sees_everyone():
    assert 'remaining_days": 13' in call("E201", "get_leave_balance", employee_id="E102")


@pytest.mark.parametrize("caller, target", [("E101", "E102"), ("", "E102"), ("E999", "E999")])
def test_others_are_refused(caller, target):
    result = call(caller, "get_leave_balance", employee_id=target)
    assert "Access denied" in result and "remaining_days" not in result


def test_sql_in_an_argument_is_harmless():
    result = call("E102", "get_leave_balance", employee_id="E102' OR '1'='1")
    assert "Access denied" in result and "remaining_days" not in result


@pytest.mark.parametrize("url, sql", [
    (MCP_DATABASE_URL, "SELECT pan FROM employees"),
    (MCP_DATABASE_URL, "UPDATE leave_balances SET used_days = 0"),
    (AGENT_DATABASE_URL, "SELECT full_name FROM employees"),
])
def test_database_logins_are_limited(url, sql):
    with psycopg.connect(url) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute(sql)
