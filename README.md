# tg-round

Turns any video into a Telegram round video (a video note, the circular kind you normally record in the app).

![Sending a video to the bot in Telegram Desktop and getting a round video back](docs/demo.gif)

Telegram only draws the circle for messages sent as video notes, and the official apps make those only from the camera. Bots can send one from any file, so this uses a bot of your own: the video is cropped to a square, the bot sends it to you as a round video, and you forward it to whoever you want.

There are two ways to use it, and they work together:

- Send a video to your bot from any Telegram app. It replies with the round version.
- On macOS, drop video files on a small app. They arrive as round videos in your chat with the bot.

The bot only answers the account that set it up and any others you allow. Messages from anyone else are ignored and their files are never downloaded.

<img src="docs/screenshot.png" width="600" alt="A chat with the bot: a landscape video sent, and the round video it sent back">


## Requirements

ffmpeg with libx264 and curl. The bot also needs Python 3.10 or newer and [python-telegram-bot](https://python-telegram-bot.org), installed into a virtual environment below. The drop app needs macOS and nothing else.

## Setup

1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot` and copy the token.
2. Open your new bot and press Start.
3. Run the setup and paste the token when asked:

```
./tg-round.sh --setup
```

It checks the token, reads your user ID from the Start message and saves both to `~/.config/tg-round.env`, readable only by you. Run it before the bot is running anywhere, because a running bot consumes the Start message. Running it again later, for example after revoking the token, keeps the saved user ID.

The file has two lines, `BOT_TOKEN` and `CHAT_ID`. `CHAT_ID` is your user ID: the bot answers it, and the macOS app and command line send their round videos there. Set `TG_ROUND_CONF` to use a different file.

To let other people use your bot, add their numeric user IDs as one comma-separated line, for example `ALLOWED_IDS=123456789,987654321`, and restart the bot. They send videos to the bot the same way and get the round versions back in their own chat. Running setup again keeps this line.

## Running the bot

On a Linux server with systemd, from this folder (on Debian and Ubuntu, `apt install python3-venv` first):

```
sudo TG_ROUND_CONF=/etc/tg-round.env ./tg-round.sh --setup
sudo install -d /opt/tg-round
sudo install -m 755 tg-round.sh tg-round-bot.py /opt/tg-round/
sudo python3 -m venv /opt/tg-round/venv
sudo /opt/tg-round/venv/bin/pip install -r requirements.txt
sudo install -m 644 tg-round-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tg-round-bot
```

The service runs as a temporary system user and gets the token from `/etc/tg-round.env` through systemd credentials. Each video is downloaded to a private temp folder that is deleted as soon as the reply is sent, so nothing stays on the server. ffmpeg runs at low priority. Logs are in `journalctl -u tg-round-bot`.

Anywhere else, run it in the foreground with `~/.config/tg-round.env`:

```
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python tg-round-bot.py
```

Only one copy of the bot can poll a token at a time. A second one makes Telegram answer both with 409 errors.

`venv/bin/python tg-round-bot.py --selftest` checks the sender filter without a token.

## macOS app

```
macos/build.sh
```

This builds `Telegram Round.app` in this folder. Move it anywhere, double-click it once to paste the token (same as `--setup`), then drop videos on it. Your originals are never touched, and the converted copy is deleted once it has been sent. Without a config it only makes a square copy named `name_round.mp4` next to each original.

The app has its own copy of `tg-round.sh`, so rebuild it after changing the script.

## Command line

```
./tg-round.sh clip.mov another.mp4
```

With a config, each file is converted, sent, and the converted copy deleted. Without one, it writes `clip_round.mp4` and `another_round.mp4` next to the originals and prints their paths. If sending fails, the copy is kept.

## Limits

![A 16:9 video with its center square marked, next to the round video made from it](docs/example.png)

Videos are center-cropped and scaled to 640x640, the largest size Telegram's own client library allows for video notes. Anything past 59 seconds is cut, since video notes are limited to one minute.

Bots can only download files up to 20 MB. Send videos to the bot as normal videos rather than as files, so Telegram compresses them first.

## Forwarding without "Forwarded from"

Turn on Hide Sender Name while forwarding and the round video goes out as your own message.

On a phone, forward it, pick the chat, tap the forwarded message bar above the text box and choose Hide Sender Name.

In Telegram Desktop, forward it, pick the chat, then click the Forward bar above the text box and choose Hide Sender Name. If the forward window shows checkboxes and a Send button instead, right-click Send.

## License

MIT
