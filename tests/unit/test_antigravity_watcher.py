import json
import sqlite3
from pathlib import Path
from urllib.parse import quote

from native_cases import invoke


def _append(path: Path, *events: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        for event in events:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")


def _init_db(db_path: Path, rows: list[tuple[str, str, str, int]]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE conversation_summaries ("
        "conversation_id TEXT PRIMARY KEY, "
        "workspace_uris TEXT NOT NULL, "
        "parent_conversation_id TEXT NOT NULL DEFAULT '', "
        "nesting_depth INTEGER NOT NULL DEFAULT 0)"
    )
    conn.executemany(
        "INSERT INTO conversation_summaries "
        "(conversation_id, workspace_uris, parent_conversation_id, nesting_depth) "
        "VALUES (?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()


async def test_antigravity_watcher_parses_turns_workspace_and_skips_subagents(make_app, tmp_path):
    brain = tmp_path / "antigravity" / "brain"
    main_id = "conv-main-001"
    sub_id = "conv-sub-002"
    ws_path = "/home/user/项目/marsupial"
    _init_db(
        tmp_path / "antigravity" / "conversation_summaries.db",
        [
            (main_id, json.dumps(["file://" + quote(ws_path)]), "", 0),
            (sub_id, json.dumps(["file://" + quote(ws_path)]), main_id, 1),
        ],
    )

    long_reply = "详细分析：" + ("A" * 4000)
    _append(
        brain / main_id / ".system_generated" / "logs" / "transcript_full.jsonl",
        {
            "step_index": "0",
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "status": "DONE",
            "created_at": "2026-12-28T10:00:00Z",
            "content": "<USER_REQUEST>\n用中文写计划\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\ntime\n</ADDITIONAL_METADATA>",
        },
        {
            "step_index": "1",
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "status": "DONE",
            "created_at": "2026-12-28T10:00:05Z",
            "tool_calls": [{"name": "read_file"}],
        },
        {
            "step_index": "2",
            "source": "MODEL",
            "type": "GENERIC",
            "status": "DONE",
            "created_at": "2026-12-28T10:00:06Z",
            "content": "ignored tool output",
        },
        {
            "step_index": "3",
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "status": "DONE",
            "created_at": "2026-12-28T10:00:10Z",
            "content": long_reply,
        },
    )
    _append(
        brain / sub_id / ".system_generated" / "logs" / "transcript_full.jsonl",
        {
            "step_index": "0",
            "source": "USER_EXPLICIT",
            "type": "USER_INPUT",
            "status": "DONE",
            "created_at": "2026-12-28T10:01:00Z",
            "content": "<USER_REQUEST>\nsubagent task\n</USER_REQUEST>",
        },
        {
            "step_index": "1",
            "source": "MODEL",
            "type": "PLANNER_RESPONSE",
            "status": "DONE",
            "created_at": "2026-12-28T10:01:05Z",
            "content": "subagent done",
        },
    )

    options = {
        "connector": {
            "local_antigravity": {
                "root": str(brain),
                "start_at": "beginning",
                "max_message_chars": 10000,
            }
        }
    }
    async with make_app("default", components=options, jobs={"watch_antigravity": {"enabled": True}}) as app:
        result = await invoke(app, "watch_antigravity")
        assert result.success and not result.answer["failed_files"], result.answer
        state = await (await app.component("inbox", "auto_memory")).state()
        assert [(r["item"]["session_key"], r["item"]["turn_id"], r["item"]["ranges"]) for r in state["ready"]] == [
            (f"antigravity/{main_id}", "step-0", [[1, 2]])
        ]
        transcript = tmp_path / "workspace" / "resource" / "antigravity" / main_id / "messages.jsonl"
        rows = [json.loads(line) for line in transcript.read_text(encoding="utf-8").splitlines()]
        assert [row["role"] for row in rows] == ["user", "assistant"]
        assert rows[0]["content"][0]["text"] == "用中文写计划"
        assert rows[0]["working_directory"] == ws_path
        assert rows[1]["content"][0]["text"] == long_reply
        assert rows[1]["phase"] == "final_answer"
        assert not (tmp_path / "workspace" / "resource" / "antigravity" / sub_id / "messages.jsonl").exists()
