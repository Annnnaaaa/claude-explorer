# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Claude Explorer is a Python CLI tool (standard library only, Python 3.8+) that serves a local, desktop-app-like viewer for Claude Code data stored in `~/.claude` and the Claude desktop app's data directory. It can also export a self-contained static HTML file.

## Build & Run Commands

```bash
python claude_explorer.py              # serve on http://localhost:8765 and open the browser
python claude_explorer.py --no-open -v # serve without opening a browser, log requests
python claude_explorer.py --static     # export ~/claude-explorer.html
python claude_explorer.py --json > claude-data.json
python -m unittest discover -s tests   # or: python -m pytest tests/
```

## Architecture

Everything lives in `claude_explorer.py` (Homebrew installs only this file, so keep it single-file):

1. **Readers**: `iter_jsonl`, `safe_read_json`, `safe_read_text` always decode UTF-8 (the platform default codec silently truncated transcripts on Windows).
2. **`summarize_transcript`**: one pass over a session JSONL producing the index entry: prompts, per-day/per-model token usage (deduplicated by API message id), tool counts, last recap/ask, pending AskUserQuestion, todos.
3. **`build_conversation`**: normalizes a transcript for the session view: user / command / event / assistant items, with assistant records merged by message id and tool results attached to their tool_use blocks; subagents are linked through `subagents/agent-*.meta.json` `toolUseId`.
   It also keeps the latest hand-off lists (`extract_handoffs`): items under headings such as "What you need to do" in the last text of a turn. Bump `INDEX_CACHE_VERSION` whenever the summary's shape or these rules change.
4. **Desktop metadata** (`load_desktop_sessions`, `load_plan_usage`): titles, archive state, `postTurnSummary` status/needs_action, unresolved background-task suggestions, keyed by `cliSessionId`.
   **`Checklist`**: the user's ticks and notes in `~/.claude-explorer/checklist.json`. It never writes to the history, and refuses to overwrite a damaged file.
5. **`Store`**: indexes `projects/*/*.jsonl` (+ subagents) with an mtime/size-keyed cache at `~/.cache/claude-explorer/index.json`, groups sessions by project root (worktrees collapse into their repo), and serves search from an in-memory corpus.
6. **Semantic search** (`Ollama`, `SemanticIndex`): optional, via a local Ollama server. Chunks of user/assistant text (from the search corpus) are embedded incrementally, keyed by content hash. Vectors are stored as float32 in `~/.cache/claude-explorer/semantic/<model>/`, and cosine search runs in pure Python, or numpy if available. `ask()` yields NDJSON events (sources, answer deltas, done) for retrieval-augmented answers.
7. **HTTP server** (`make_handler`, `serve`): GET `/`, `/api/index`, `/api/misc`, `/api/checklist`, `/api/prompts`, `/api/search`, `/api/session/<id>`, `/api/session/<id>/agent/<agentId>`, `/api/semantic/status`, `/api/semantic/search`; POST `/api/checklist`, `/api/semantic/index`, `/api/ask` (streams NDJSON). Binds 127.0.0.1, rejects non-localhost Host headers, and POSTs require `Content-Type: application/json` plus a localhost Origin when one is sent.
8. **`HTML_TEMPLATE`**: the single-page app (vanilla JS, hash routing, SVG charts; Marked + DOMPurify from cdnjs). `window.__STATIC__` is `null` in server mode and holds all data in static exports, where `staticApi` stands in for the endpoints.

The template is a Python raw string, so it must never contain three consecutive single quotes.
