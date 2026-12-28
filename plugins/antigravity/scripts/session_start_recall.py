import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def _post_job(base_url: str, token: str, job: str, payload: dict) -> dict | None:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        f"{base_url}/jobs/{job}",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("success"):
        return None
    return data.get("answer")


def main() -> None:
    raw = sys.stdin.read().strip()
    event = json.loads(raw) if raw else {}
    base_url = os.environ.get("REME_URL", "http://127.0.0.1:2333").rstrip("/")
    token = os.environ.get("REME_TOKEN", "")

    candidates = []
    for item in event.get("workspacePaths") or []:
        if isinstance(item, str) and item:
            candidates.append(Path(item).resolve())
    cwd = event.get("cwd")
    if isinstance(cwd, str) and cwd:
        candidates.append(Path(cwd).resolve())

    sections = []

    global_ctx = _post_job(base_url, token, "list_context", {"type": "global", "limit": 1})
    if isinstance(global_ctx, dict):
        items = (global_ctx.get("global") or {}).get("items") or []
        if items and (items[0].get("summary") or "").strip():
            sections.append(f"## ReMe 全局偏好（remefs://global）\n{items[0]['summary'].strip()}")

    bindings = _post_job(base_url, token, "manage_project", {"action": "list"}) if candidates else None
    matched_project = None
    best_depth = -1
    if isinstance(bindings, list):
        for entry in bindings:
            raw_path = entry.get("path")
            name = entry.get("project_name")
            if not raw_path or not name:
                continue
            bound = Path(raw_path).resolve()
            for cand in candidates:
                if cand == bound or cand.is_relative_to(bound):
                    depth = len(bound.parts)
                    if depth > best_depth:
                        best_depth = depth
                        matched_project = name

    if matched_project:
        proj_ctx = _post_job(
            base_url,
            token,
            "list_context",
            {"type": "project", "project_name": matched_project, "limit": 1},
        )
        if isinstance(proj_ctx, dict):
            items = (proj_ctx.get("project") or {}).get("items") or []
            if items and (items[0].get("summary") or "").strip():
                sections.append(
                    f"## ReMe 项目记忆：{matched_project}（remefs://project/{matched_project}）\n"
                    f"{items[0]['summary'].strip()}"
                )

    if not sections:
        sys.stdout.write("{}\n")
        return

    text = "\n\n".join(sections)
    sys.stdout.write(
        json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": text}}]}, ensure_ascii=False) + "\n"
    )


if __name__ == "__main__":
    main()
