import json
import re
import sqlite3
from contextlib import closing
from urllib.parse import unquote, urlparse

from reme.app import register

from .base import InvalidRecord, content, message
from .base_jsonl import BaseJsonlWatcher
from .jsonl_replay import defer_parts


@register("antigravity")
class AntigravityWatcher(BaseJsonlWatcher):
    pattern = "*/.system_generated/logs/transcript_full.jsonl"
    session_from_top_dir = True

    @staticmethod
    def record_content(record, role):
        raw = record.get("content") or ""
        if role == "user":
            match = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", raw, re.S)
            text = (match.group(1) if match else raw).strip()
        else:
            text = raw.strip()
        return content([{"type": "text", "text": text}]) if text else []

    def parse(self, record, state):
        if "ignore" not in state:
            db_path = self.root.parent / "conversation_summaries.db"
            if not db_path.is_file():
                state["ignore"] = False
                state["cwd"] = None
            else:
                with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                    db.execute("PRAGMA trusted_schema = OFF")
                    row = db.execute(
                        "SELECT workspace_uris, parent_conversation_id, nesting_depth "
                        "FROM conversation_summaries WHERE conversation_id = ?",
                        (state["session_id"],),
                    ).fetchone()
                if row is not None:
                    workspace_uris, parent_id, nesting_depth = row
                    cwd = None
                    if workspace_uris:
                        for uri in json.loads(workspace_uris):
                            if isinstance(uri, str) and uri.startswith("file://"):
                                cwd = unquote(urlparse(uri).path)
                                break
                    state["ignore"] = bool(parent_id) or int(nesting_depth or 0) > 0
                    state["cwd"] = cwd
        if state.get("ignore"):
            return None

        if record.get("status") != "DONE":
            return None
        step_index = record.get("step_index")
        if step_index is None or step_index == "":
            return InvalidRecord("missing Antigravity step_index")
        step = str(step_index)
        when = record.get("created_at")
        kind = record.get("type")
        source = record.get("source")

        if kind == "USER_INPUT" and source == "USER_EXPLICIT":
            parts = defer_parts(record, self.record_content(record, "user"))
            if not parts:
                return None
            state.update(turn_id=f"step-{step}", active=True, sequence=0)
            return message(state, "user", parts, when, identity=f"user-{step}")

        if kind == "PLANNER_RESPONSE" and source == "MODEL":
            if not state.get("active"):
                return None
            parts = defer_parts(record, self.record_content(record, "assistant"))
            phase = "commentary" if record.get("tool_calls") else "final_answer"
            return message(state, "assistant", parts, when, phase=phase, identity=f"assistant-{step}")

        return None
