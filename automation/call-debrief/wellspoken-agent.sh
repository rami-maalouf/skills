#!/bin/zsh
# wellspoken-agent.sh - the launchd entry for speaking scores (com.rami.wellspoken-score).
# launchd starts it when a request lands in the queue folder, and every 10 min as a fallback
# (that is how a call that is still analyzing, or a failed attempt, gets picked up again).
# it runs as /bin/zsh on purpose: zsh holds the full disk access that python inherits.
set -uo pipefail
exec /opt/homebrew/bin/python3 "${0:A:h}/wellspoken.py" process
