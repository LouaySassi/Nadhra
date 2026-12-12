# Architecture map

Core starts one camera worker and optionally an audio worker. Bootstrap injects dependencies. Pipelines own interpretation. JSON Lines publishes candidates. Only Core validates foreground and executes. See diagrams in the main guide.



Check from the project root with `.\run.cmd mock`.

[Project guide](../../README.md)
