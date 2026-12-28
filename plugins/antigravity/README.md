# ReMe Antigravity 插件

## 1. 启动 ReMe 后端（使用原生 Antigravity 采集预设）

```bash
reme start config=default_agy
```

`default_agy` 继承 `default_as`（默认模型 `qwen4-35b-a3b`），关闭 `codex` / `claude_code` 采集，仅启用 `watch_antigravity`（读取 `${REME_ANTIGRAVITY_BRAIN:-~/.gemini/antigravity/brain}/*/\.system_generated/logs/transcript_full.jsonl`，并从 `conversation_summaries.db` 获取 `workspace_uris` 及跳过子代理会话）。

## 2. 安装插件到 Antigravity

```bash
agy plugin install /path/to/ReMe_agy/plugins/antigravity
```

默认连接 `http://127.0.0.1:2333/mcp`；若 ReMe 跑在远端机器或非默认端口，请同步修改 `mcp_config.json` 的 `url` 并设置环境变量 `REME_URL`（如需要令牌则同时设置 `REME_TOKEN`）。

## 3. 行为边界

- `SessionStart` 仅注入 `global/SUMMARY.md` 和当前工作区匹配的项目 `SUMMARY.md`（不注入 `session/` 列表或 `DRAFT.md`）；ReMe 不可达时自动 fail-open 返回 `{}`。
- 按需下钻通过 ReMe MCP 工具完成：`list_context`、`list_frontmatter`、`search`、`traverse`、`shell`。
