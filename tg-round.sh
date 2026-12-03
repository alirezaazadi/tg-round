#!/bin/bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

SIZE=640
MAX_SECONDS=59
CONF="${TG_ROUND_CONF:-$HOME/.config/tg-round.env}"

conf() { [ -f "$CONF" ] && sed -n "s/^$1=//p" "$CONF" | head -1 || true; }
tg() { local method=$1; shift; curl -sS -K <(printf 'url = "https://api.telegram.org/bot%s/%s"\n' "$BOT_TOKEN" "$method") "$@"; }

if [ "${1:-}" = "--setup" ]; then
  if [ -t 0 ]; then read -rsp "Bot token: " BOT_TOKEN; echo >&2; else BOT_TOKEN=$(cat); fi
  BOT_TOKEN=$(printf %s "$BOT_TOKEN" | tr -d '[:space:]')
  case "$(tg getMe)" in
    *'"ok":true'*) ;;
    *) echo "Telegram rejected that token. Copy it again from @BotFather." >&2; exit 1 ;;
  esac
  CHAT_ID=$(conf CHAT_ID)
  [ -n "$CHAT_ID" ] || CHAT_ID=$(tg getUpdates | grep -o '"chat":{"id":-\{0,1\}[0-9]*' | head -1 | cut -d: -f3 || true)
  [ -n "$CHAT_ID" ] || { echo "Token is fine, but no chat found. Open your bot in Telegram, press Start, then try again." >&2; exit 1; }
  umask 077
  mkdir -p "$(dirname "$CONF")"
  ALLOWED_IDS=$(conf ALLOWED_IDS)
  printf 'BOT_TOKEN=%s\nCHAT_ID=%s\n' "$BOT_TOKEN" "$CHAT_ID" > "$CONF"
  [ -z "$ALLOWED_IDS" ] || printf 'ALLOWED_IDS=%s\n' "$ALLOWED_IDS" >> "$CONF"
  chmod 600 "$CONF"
  echo "Saved to $CONF. Round videos go to user ID $CHAT_ID, and the bot answers only that account."
  exit 0
fi

[ $# -gt 0 ] || { echo "usage: $(basename "$0") video..." >&2; exit 1; }
command -v ffmpeg >/dev/null || { echo "ffmpeg not found. Install it first (brew install ffmpeg, apt install ffmpeg)." >&2; exit 1; }
BOT_TOKEN=$(conf BOT_TOKEN)
CHAT_ID=$(conf CHAT_ID)

for src in "$@"; do
  base=$(basename "$src")
  out="$(dirname "$src")/${base%.*}_round.mp4"

  ffmpeg -nostdin -y -loglevel error -i "$src" -t "$MAX_SECONDS" \
    -vf "crop='min(iw,ih)':'min(iw,ih)',scale=$SIZE:$SIZE,setsar=1" \
    -c:v libx264 -preset medium -crf 23 -pix_fmt yuv420p \
    -c:a aac -b:a 96k -movflags +faststart "$out"

  if [ -n "$BOT_TOKEN" ] && [ -n "$CHAT_ID" ]; then
    resp=$(tg sendVideoNote --form-string "chat_id=$CHAT_ID" --form-string "length=$SIZE" \
      -F 'video_note=@-;filename=note.mp4' < "$out")
    case "$resp" in
      *'"video_note"'*) rm -f "$out"; echo "sent $base to Telegram as a round video" >&2 ;;
      *) echo "Telegram did not accept it as a round video: $resp" >&2; exit 1 ;;
    esac
  else
    echo "$out"
  fi
done
