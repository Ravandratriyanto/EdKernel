#!/usr/bin/env bash
# Scan every TRACKED file for live API keys.
#
# hooks/pre-commit already blocks keys at commit time, but only on machines
# where `git config core.hooksPath hooks` was run, and `--no-verify` skips it.
# This is the backstop: same patterns, run on the server, over the whole tree.
#
# Prints only enough of a hit to identify it, never the whole key.

set -uo pipefail

PATTERNS=$'Groq\tgsk_[A-Za-z0-9]{20,}
Tavily\ttvly-(dev-)?[A-Za-z0-9_-]{20,}
OpenAI\tsk-(proj-)?[A-Za-z0-9_-]{20,}
AWS access key\tAKIA[0-9A-Z]{16}
Anthropic\tsk-ant-[A-Za-z0-9_-]{20,}'

found=0
while IFS=$'\t' read -r name regex; do
    [[ -z "$name" ]] && continue
    # -I skips binary files; git grep only looks at tracked files.
    while IFS= read -r hit; do
        [[ -z "$hit" ]] && continue
        file=${hit%%:*}
        key=${hit#*:}
        echo "  $name: ${key:0:8}...${key: -4}  in $file" >&2
        found=1
    done < <(git grep -I -o -E "$regex" -- . | sort -u)
done <<< "$PATTERNS"

if (( found )); then
    echo >&2
    echo "Live API key(s) in tracked files. Treat each as burned: rotate it, then remove it." >&2
    exit 1
fi
echo "no keys found in tracked files"
