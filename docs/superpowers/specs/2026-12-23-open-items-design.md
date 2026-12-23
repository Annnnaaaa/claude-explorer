# Open items: what is left for me

Approved 2026-12-23.

**Why.** Claude ends its messages with steps for the user ("What you need to do", "Still left", "To deploy"). The Open items page ignored them, so finding what was still waiting meant rereading sessions.

**Goals.** See what is on me, what work is unfinished and what is done, across sessions; tick items off; add my own.
**Non-goals.** Changing the history, or deciding by itself that something is done.

## Approaches

- **Rules on headings and lists, inside the existing Open items page (chosen).** Instant, runs in the indexing pass that already exists. Misses steps written as plain prose.
- **Local model reads every session.** Might catch unusual wording, but took over 75 seconds for one message on this CPU.
- **A separate To-do page.** Two overlapping places to check.

## Design

- `extract_handoffs(text)` finds list items under cue headings (English, Russian, Armenian). `summarize_transcript` runs it on the last text of each turn and keeps the latest lists per session, with the number of prompts sent so far, so the page can say how many replies followed.
- An item is **on you** when its heading addresses the user, or when it reads as an instruction under a neutral heading ("Still left"). Everything else is **unfinished work**.
- Only the newest list of a session counts. Older lists are folded away, without items repeated in newer ones.
- Replies after a list show a "may be done" note. Nothing is ticked automatically.
- Item keys are hashes of the normalized text, so a repeated item keeps its tick; a reworded one comes back.
- `Checklist` stores ticks and own notes in `~/.claude-explorer/checklist.json` (not the cache folder, which is safe to delete). Ticks from the old browser storage are imported once.
- Endpoints: GET and POST `/api/checklist`. Static exports embed a copy and keep new ticks in the browser.
- UI: tabs On me / Unfinished work / Done, grouped by session. The same items show on the session, project and overview pages; the sidebar badge counts On me.
