---
name: reme-memory
description: Query ReMe global preferences, project decisions, topic notes, and original conversation evidence via MCP. Use when SessionStart summaries are insufficient or when tracing why a decision was made.
---

# ReMe Memory

- Use `list_context` for current confirmed summaries (`global` / `project`).
- Use `list_frontmatter` on `remefs://project/<name>` or `remefs://global` to browse topic descriptions and `memory_tags` without reading full bodies.
- Use `search` with `query` and/or `tags` for exact keyword/window matches with line numbers (no embeddings).
- Use `traverse` (`direction="forward"` or `"backward"`) to inspect evidence links and impacted summaries.
- Use `shell` (`cat` / `sed -n 'a,bp'`) to read a topic note or verify original quoted turns under `remefs://resource/antigravity/...`.
- Never treat `remefs://global/DRAFT.md` as confirmed user requirements.
