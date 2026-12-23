# Claude Explorer

An interactive dashboard for exploring your [Claude Code](https://claude.ai/code) session history, settings, plans, and usage statistics.

![Dashboard](https://img.shields.io/badge/Claude-Explorer-c9885a?style=flat-square)
![Python](https://img.shields.io/badge/python-3.8+-blue?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)

## Features

Claude Explorer runs a small local web server (Python standard library only, nothing to install) and gives you a desktop-app-like viewer for everything Claude Code has stored on your machine:

- **Sessions**: every session in every project, grouped by date or project, with desktop app titles and archive state, a filter box, and a "show archived" toggle.
- **Conversation view**: Markdown-rendered messages, collapsible tool calls with their inputs and results (diffs for edits, commands for shell calls), thinking blocks, images, chapters, and question cards. Subagent transcripts open from their Agent call.
- **Open items**: what is left, read from your history. **On me** collects the steps Claude left for you ("What you need to do", "Still left", "To deploy"), questions you never answered, and your own notes. **Unfinished work** lists what Claude said is not built, tested or finished, plus open task lists. Tick items off as you do them; your history is never changed. If you kept talking after a list, it says so, because some of it may already be done. Lists are recognized by their headings (English, Russian and Armenian), so steps written as plain sentences are not picked up.
- **Search**: full-text search across all conversations, optionally including tool calls and their output. Click a hit to jump to that exact message.
- **Semantic search and Ask (optional, local)**: search by meaning instead of exact words, or ask a question and get an answer from a local model that cites your past messages. Runs through [Ollama](https://ollama.com) on your own machine, see [Semantic search](#semantic-search-and-ask).
- **Your prompts**: every prompt you sent, newest first, across all projects.
- **Usage**: tokens per day, model and project (computed from transcripts, subagents included), plan-limit history from the desktop app, most used tools, and a weekday x hour heatmap.
- **Projects**: per-project stats, sessions, open items, memory and CLAUDE.md files.
- **Tasks, Plans, Memory, Skills, Settings**: `~/.claude/tasks`, plan files, global and per-project memory, skills/agents/plugin skills, and configuration.

## Installation

### Using Homebrew (macOS/Linux)

```bash
brew install kaymo-ai/claude-explorer/claude-explorer
```

### Manual Installation

```bash
# Clone the repository
git clone https://github.com/kaymo-ai/claude-explorer.git
cd claude-explorer

# Make executable and add to PATH
chmod +x claude-explorer
sudo ln -s $(pwd)/claude-explorer /usr/local/bin/claude-explorer
```

### Direct Download

```bash
# Download and run directly
curl -fsSL https://raw.githubusercontent.com/kaymo-ai/claude-explorer/main/claude-explorer -o claude-explorer
chmod +x claude-explorer
./claude-explorer
```

## Usage

```bash
# Start the viewer at http://localhost:8765 and open it in your browser
claude-explorer
```

Data is read live from disk: use **Refresh** in the sidebar (or switch back to the tab) to pick up new sessions. A small index cache in `~/.cache/claude-explorer/` makes restarts fast. Your ticks and notes are kept separately in `~/.claude-explorer/checklist.json`; back that file up if you care about them.

### Command Line Options

```
Usage: claude-explorer [OPTIONS]

Options:
  -V, --version           Show version number
  -d, --claude-dir PATH   Path to Claude directory (default: ~/.claude)
  --desktop-dir PATH      Claude desktop app data dir (titles, archive state, plan usage)
  --port N                Port for the local server (default: 8765, next free port is used)
  --no-open               Do not open the browser
  --no-cache              Do not read/write the index cache
  --static                Export a self-contained HTML file instead of serving
  -o, --output PATH       Static export path (implies --static; default: ~/claude-explorer.html)
  --json                  Print the index and metadata as JSON
  --ollama-url URL        Ollama server (default: $OLLAMA_HOST or http://127.0.0.1:11434)
  --embed-model NAME      Embedding model for semantic search (default: embeddinggemma)
  --chat-model NAME       Chat model for Ask (default: gemma3:4b)
  -v, --verbose           Show detailed progress (and request logs)
  -h, --help              Show this help message
```

The static export embeds all conversations with tool output trimmed. Subagent transcripts, semantic search and Ask are only available in server mode.

## Semantic search and Ask

Both features are optional and run entirely on your computer.

1. Install [Ollama](https://ollama.com/download) and start it.
2. Pull an embedding model (about 620 MB, multilingual):
   ```bash
   ollama pull embeddinggemma
   ```
3. For **Ask**, also pull a chat model. `gemma3:4b` (about 3.3 GB) gives better answers; `gemma3:1b` (about 0.8 GB) is much faster on a CPU-only machine:
   ```bash
   ollama pull gemma3:4b
   ```
4. Open **Search → Semantic** (or **Ask**) and click **Build index**.

The index covers your prompts and Claude's text replies (not tool output). It is stored in `~/.cache/claude-explorer/semantic/<model>/`. Without a GPU, the first build can take an hour or more for a long history (about 85 minutes for 17,000 passages on an 8-thread CPU). After that, each start of the viewer only embeds new messages. Any Ollama embedding or chat model works: pass `--embed-model` / `--chat-model`, or pick the chat model in the Ask view. If `numpy` is installed it is used to speed up similarity search, but it is not required.

## What Data is Included?

| Source | Used for |
|------|-------------|
| `~/.claude/projects/<project>/<session>.jsonl` | Conversations, prompts, token usage, tool calls, open questions |
| `~/.claude/projects/<project>/<session>/subagents/` | Subagent transcripts and their token usage |
| `~/.claude/projects/<project>/memory/` | Per-project memory |
| `~/.claude/tasks/`, `~/.claude/todos/` | Task lists |
| `~/.claude/plans/`, `skills/`, `agents/`, `commands/`, `plugins/` | Plans, skills, plugins |
| `~/.claude/CLAUDE.md`, `settings*.json`, `history.jsonl` | Global instructions and configuration |
| Claude desktop app data (`%APPDATA%\Claude`, `~/Library/Application Support/Claude`, `~/.config/Claude`) | Session titles, archived flag, status / "needs action", suggested follow-ups, plan usage history |

## Privacy & Security

- **Local only**: The server listens on 127.0.0.1 only, rejects requests for other host names, and never writes to `~/.claude`.
- **No network requests with your data**: Marked and DOMPurify are loaded from cdnjs (pinned versions with integrity hashes) for Markdown rendering; your data is never transmitted. Semantic search and Ask only talk to your local Ollama server.
- **Keep your history**: Claude Code deletes transcripts older than `cleanupPeriodDays` (30 by default). To keep everything, set a large value in `~/.claude/settings.json`, e.g. `"cleanupPeriodDays": 99999`, and back up `~/.claude/projects`.
- **No tracking**: No analytics or telemetry of any kind.

## Requirements

- Python 3.8+
- Claude Code installed (`~/.claude` directory exists)

## Development

```bash
# Clone the repo
git clone https://github.com/kaymo-ai/claude-explorer.git
cd claude-explorer

# Run locally
./claude-explorer -v

# Run tests (pytest or the standard library runner)
python -m pytest tests/
python -m unittest discover -s tests
```

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) for details.

## Acknowledgments

- Built for use with [Claude Code](https://claude.ai/code) by Anthropic
- Uses [Marked](https://marked.js.org/) and [DOMPurify](https://github.com/cure53/DOMPurify) for Markdown rendering
