#!/usr/bin/env bash
set -euo pipefail

run_first() {
    local candidate
    for candidate in "$@"; do
        if command -v "$candidate" >/dev/null 2>&1; then
            exec "$candidate"
        fi
    done
    return 1
}

case "${1:-}" in
    terminal) run_first ghostty || true ;;
    browser) run_first brave-browser brave-browser-stable brave firefox chromium || true ;;
    sublime) run_first subl sublime_text || true ;;
    codium) run_first codium code || true ;;
    telegram) run_first telegram-desktop Telegram || true ;;
    discord) run_first discord vesktop || true ;;
    obsidian) run_first obsidian || true ;;
    spotify) run_first spotify-launcher spotify || true ;;
esac
notify-send "Umbriel" "Application not installed: ${1:-unknown}" 2>/dev/null || true
exit 127
