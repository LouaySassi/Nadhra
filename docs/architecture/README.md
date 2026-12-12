# Architecture map

Core starts one camera worker and optionally an audio worker. Bootstrap injects dependencies. Pipelines own interpretation. JSON Lines publishes candidates. Only Core validates foreground and executes. See diagrams in the main guide.

Core lives at the repository root: core.py routes, shortcuts.py lists what may be opened, agent.py talks to Gemini, desktop.py is the only file that acts on Windows, and dock/ draws the state. The [handoff](../integration/) shows how they link.



Check from the project root with `.\run.cmd mock`.

[Project guide](../../README.md)
