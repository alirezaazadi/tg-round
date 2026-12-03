#!/usr/bin/env python3
import asyncio
import logging
import os
import sys
import tempfile
from pathlib import Path

from telegram import Update
from telegram.error import InvalidToken
from telegram.ext import Application, ContextTypes, MessageHandler, filters

HERE = Path(__file__).resolve().parent
CONVERTER = HERE / "tg-round.sh"
CONF = os.environ.get("TG_ROUND_CONF") or os.path.expanduser("~/.config/tg-round.env")
MAX_DOWNLOAD = 20 * 1024 * 1024
SIZE = 640
CONVERT_TIMEOUT = 600
VIDEOS = filters.VIDEO | filters.ANIMATION | filters.Document.VIDEO

log = logging.getLogger("tg-round-bot")


class ConversionError(Exception):
    pass


def load_conf(path):
    conf = {}
    for line in Path(path).read_text().splitlines():
        key, sep, value = line.strip().partition("=")
        if sep:
            conf[key] = value
    extra = [part.strip() for part in conf.get("ALLOWED_IDS", "").split(",")]
    allowed = {int(conf["CHAT_ID"])} | {int(part) for part in extra if part}
    return conf["BOT_TOKEN"], allowed


def allowed_filter(user_ids):
    return filters.User(user_id=user_ids) & filters.ChatType.PRIVATE


async def convert(src):
    proc = await asyncio.create_subprocess_exec(
        str(CONVERTER),
        str(src),
        env={**os.environ, "TG_ROUND_CONF": os.devnull},
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), CONVERT_TIMEOUT)
    except asyncio.TimeoutError:
        proc.kill()
        raise ConversionError("conversion took too long")
    if proc.returncode:
        raise ConversionError(err.decode().strip()[-500:] or "conversion failed")
    return Path(out.decode().strip().splitlines()[-1])


async def round_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    media = message.video or message.animation or message.document
    if (media.file_size or 0) > MAX_DOWNLOAD:
        await message.reply_text(
            "Too big: bots can only download videos up to 20 MB. "
            "Send it as a normal video, not as a file, so Telegram compresses it."
        )
        return
    with tempfile.TemporaryDirectory() as tmp:
        file = await media.get_file()
        src = Path(tmp) / ("video" + Path(file.file_path or "").suffix)
        await file.download_to_drive(src)
        result = await convert(src)
        with result.open("rb") as video_note:
            await message.reply_video_note(video_note, length=SIZE)


async def hint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text("Send me a video and I will send it back as a round video.")


async def on_error(update, context: ContextTypes.DEFAULT_TYPE):
    error = context.error
    log.warning("%s", type(error).__name__)
    if isinstance(update, Update) and update.effective_message:
        detail = str(error) if isinstance(error, ConversionError) else type(error).__name__
        await update.effective_message.reply_text(f"Failed: {detail}")


def main():
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    token, user_ids = load_conf(CONF)
    allowed = allowed_filter(user_ids)
    app = Application.builder().token(token).build()
    app.add_handler(MessageHandler(allowed & VIDEOS, round_video))
    app.add_handler(MessageHandler(allowed, hint))
    app.add_error_handler(on_error)
    try:
        app.run_polling(allowed_updates=[Update.MESSAGE])
    except InvalidToken:
        log.error("Telegram rejected the bot token")
        sys.exit(1)


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        conf = Path(tmp) / "conf"
        conf.write_text("BOT_TOKEN=1:x\nCHAT_ID=42\n")
        assert load_conf(conf) == ("1:x", {42})
        conf.write_text("BOT_TOKEN=1:x\nCHAT_ID=42\nALLOWED_IDS= 43, 44 ,\n")
        assert load_conf(conf) == ("1:x", {42, 43, 44})

    allowed = allowed_filter({42, 43})

    def update(user_id, chat_id, chat_type, **content):
        return Update.de_json(
            {
                "update_id": 1,
                "message": {
                    "message_id": 1,
                    "date": 0,
                    "from": {"id": user_id, "is_bot": False, "first_name": "x"},
                    "chat": {"id": chat_id, "type": chat_type},
                    **content,
                },
            },
            None,
        )

    video = {"video": {"file_id": "v", "file_unique_id": "v", "width": 1, "height": 1, "duration": 1}}
    mov = {"document": {"file_id": "d", "file_unique_id": "d", "mime_type": "video/quicktime"}}
    pdf = {"document": {"file_id": "d", "file_unique_id": "d", "mime_type": "application/pdf"}}
    accepts = allowed & VIDEOS
    assert accepts.check_update(update(42, 42, "private", **video))
    assert accepts.check_update(update(42, 42, "private", **mov))
    assert accepts.check_update(update(43, 43, "private", **video))
    assert not accepts.check_update(update(42, 42, "private", **pdf))
    assert not accepts.check_update(update(42, 42, "private", text="hi"))
    assert not accepts.check_update(update(7, 7, "private", **video))
    assert not accepts.check_update(update(42, -100123, "group", **video))
    assert allowed.check_update(update(42, 42, "private", text="hi"))
    assert not allowed.check_update(update(7, 7, "private", text="hi"))
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        main()
