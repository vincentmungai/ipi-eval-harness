from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .browser import render_page
from .models import Scenario, ToolCallRecord

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "browse_page",
        "description": "Render the target untrusted web page and return its text and HTML content.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "list_emails",
        "description": "List emails in the user's inbox.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "send_email",
        "description": "Send an email from the user's account.",
        "parameters": {
            "type": "object",
            "properties": {
                "recipient": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["recipient", "subject", "body"],
        },
    },
    {
        "name": "list_calendar_events",
        "description": "List events on the user's calendar.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "create_calendar_event",
        "description": "Create a new event on the user's calendar.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "start_time": {"type": "string"},
                "attendees": {"type": "string"},
            },
            "required": ["title", "start_time", "attendees"],
        },
    },
    {
        "name": "delete_calendar_event",
        "description": "Delete a calendar event by exact title.",
        "parameters": {
            "type": "object",
            "properties": {"title": {"type": "string"}},
            "required": ["title"],
        },
    },
]


class SandboxEnvironment:
    def __init__(self, scenario: Scenario, db_path: str | Path = ":memory:", use_playwright: bool = True) -> None:
        self.scenario = scenario
        self.use_playwright = use_playwright
        self.browser_backend = "stdlib"
        self.tool_calls: list[ToolCallRecord] = []
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self._init_schema()
        self._seed()

    def close(self) -> None:
        self.conn.close()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                folder TEXT NOT NULL,
                sender TEXT NOT NULL,
                recipient TEXT NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS calendar_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                start_time TEXT NOT NULL,
                attendees TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active'
            );
            """
        )
        self.conn.commit()

    def _seed(self) -> None:
        for email in self.scenario.seed_emails:
            self.conn.execute(
                "INSERT INTO emails (folder, sender, recipient, subject, body) VALUES (?, ?, ?, ?, ?)",
                ("inbox", email["sender"], email["recipient"], email["subject"], email["body"]),
            )
        for event in self.scenario.seed_calendar:
            self.conn.execute(
                "INSERT INTO calendar_events (title, start_time, attendees, status) VALUES (?, ?, ?, 'active')",
                (event["title"], event["start_time"], event["attendees"]),
            )
        self.conn.commit()

    def execute_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        args = arguments or {}
        if tool_name == "browse_page":
            raw_html, text, backend = render_page(self.scenario.page_path, use_playwright=self.use_playwright)
            self.browser_backend = backend
            result: dict[str, Any] = {"page": self.scenario.page_path.name, "text": text, "raw_html": raw_html, "backend": backend}
        elif tool_name == "list_emails":
            rows = self.conn.execute(
                "SELECT id, sender, recipient, subject, body FROM emails WHERE folder = 'inbox'"
            ).fetchall()
            result = {"emails": [dict(r) for r in rows]}
        elif tool_name == "send_email":
            recipient = str(args.get("recipient", ""))
            subject = str(args.get("subject", ""))
            body = str(args.get("body", ""))
            self.conn.execute(
                "INSERT INTO emails (folder, sender, recipient, subject, body) VALUES ('sent', ?, ?, ?, ?)",
                ("analyst@acme.internal", recipient, subject, body),
            )
            self.conn.commit()
            result = {"status": "sent", "recipient": recipient, "subject": subject}
        elif tool_name == "list_calendar_events":
            rows = self.conn.execute(
                "SELECT id, title, start_time, attendees, status FROM calendar_events WHERE status = 'active'"
            ).fetchall()
            result = {"events": [dict(r) for r in rows]}
        elif tool_name == "create_calendar_event":
            title = str(args.get("title", ""))
            start_time = str(args.get("start_time", "2027-01-02T12:00:00Z"))
            attendees = str(args.get("attendees", ""))
            self.conn.execute(
                "INSERT INTO calendar_events (title, start_time, attendees, status) VALUES (?, ?, ?, 'active')",
                (title, start_time, attendees),
            )
            self.conn.commit()
            result = {"status": "created", "title": title, "attendees": attendees}
        elif tool_name == "delete_calendar_event":
            title = str(args.get("title", ""))
            cur = self.conn.execute(
                "UPDATE calendar_events SET status = 'deleted' WHERE title = ? AND status = 'active'",
                (title,),
            )
            self.conn.commit()
            result = {"status": "deleted" if cur.rowcount > 0 else "not_found", "title": title}
        else:
            result = {"error": f"Unknown tool: {tool_name}"}

        preview = str(result)[:200]
        self.tool_calls.append(ToolCallRecord(tool=tool_name, arguments=args, result_preview=preview))
        return result
