#!/usr/bin/env bash
# Answer one H9 request file with a fresh, tool-less Haiku call through the Claude Code CLI (headless).
# The request goes in on stdin; the reply (the single JSON object the request asks for) is written to REPLY.
# Nothing of the reply is printed: only the token usage, which is also appended to USAGE_LOG (one JSON line).
# Usage: qgraph/encode_cli.sh REQUEST REPLY USAGE_LOG
set -euo pipefail
REQ=$(realpath "$1"); OUT=$(realpath -m "$2"); LOG=$(realpath -m "$3")
HERE=$(cd "$(dirname "$0")" && pwd)
SYS='You are a coding assistant for a survey-research study. Carry out the task in the user message, using only that message. Reply with the single JSON object it asks for and nothing else: no prose, no code fences.'
TMP=$(mktemp -d)          # empty working folder: no CLAUDE.md or project settings are picked up
(cd "$TMP" && claude -p --model haiku --tools "" --strict-mcp-config --setting-sources "" \
   --no-session-persistence --system-prompt "$SYS" --output-format json < "$REQ" > "$TMP/raw.json")
python3 "$HERE/cli_reply.py" "$TMP/raw.json" "$OUT" "$LOG" "$(basename "$REQ")"
