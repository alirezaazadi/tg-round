#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CONF = os.environ.get("TG_ROUND_CONF") or os.path.expanduser("~/.config/tg-round.env")
MAX_DOWNLOAD = 20 * 1024 * 1024


def load_conf():
    conf = {}
    with open(CONF) as f:
        for line in f:
            key, sep, value = line.strip().partition("=")
            if sep:
                conf[key] = value
    return conf["BOT_TOKEN"], int(conf["CHAT_ID"])


def is_owner(msg, owner):
    return msg.get("from", {}).get("id") == owner and msg.get("chat", {}).get("id") == owner


def video_of(msg):
    doc = msg.get("document") or {}
    if doc.get("mime_type", "").startswith("video/"):
        return doc
    return msg.get("video") or msg.get("animation")


def log(err):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), type(err).__name__, getattr(err, "code", ""), flush=True)


def call(token, method, wait=30, **params):
    data = urllib.parse.urlencode(params).encode()
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{method}", data, timeout=wait) as r:
        return json.load(r)["result"]


def reply(token, owner, text):
    call(token, "sendMessage", chat_id=owner, text=text)


def handle(token, owner, msg):
    media = video_of(msg)
    if not media:
        reply(token, owner, "Send me a video and I will send it back as a round video.")
        return
    if media.get("file_size", 0) > MAX_DOWNLOAD:
        reply(token, owner, "Too big: bots can only download videos up to 20 MB. Send it as a normal video, not as a file, so Telegram compresses it.")
        return
    file_path = call(token, "getFile", file_id=media["file_id"])["file_path"]
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "video" + os.path.splitext(file_path)[1])
        with urllib.request.urlopen(f"https://api.telegram.org/file/bot{token}/{file_path}", timeout=120) as r, open(src, "wb") as f:
            shutil.copyfileobj(r, f)
        result = subprocess.run([os.path.join(HERE, "tg-round.sh"), src], capture_output=True, text=True, timeout=600)
        if result.returncode:
            reply(token, owner, "Failed: " + result.stderr.strip()[-500:])


def main():
    token, owner = load_conf()
    offset = 0
    while True:
        try:
            updates = call(token, "getUpdates", wait=70, offset=offset, timeout=60, allowed_updates='["message"]')
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise
            log(e)
            time.sleep(10)
            continue
        except Exception as e:
            log(e)
            time.sleep(10)
            continue
        for update in updates:
            offset = update["update_id"] + 1
            msg = update.get("message") or {}
            if not is_owner(msg, owner):
                continue
            try:
                handle(token, owner, msg)
            except Exception as e:
                log(e)
                try:
                    reply(token, owner, f"Failed: {type(e).__name__}")
                except Exception as e2:
                    log(e2)


def selftest():
    owner = 42
    assert is_owner({"from": {"id": 42}, "chat": {"id": 42, "type": "private"}}, owner)
    assert not is_owner({"from": {"id": 7}, "chat": {"id": 7, "type": "private"}}, owner)
    assert not is_owner({"from": {"id": 42}, "chat": {"id": -100123, "type": "group"}}, owner)
    assert not is_owner({"chat": {"id": 42}}, owner)
    assert not is_owner({}, owner)
    assert video_of({"document": {"mime_type": "application/pdf"}}) is None
    assert video_of({"document": {"mime_type": "video/quicktime", "file_id": "d"}})["file_id"] == "d"
    assert video_of({"video": {"file_id": "v"}})["file_id"] == "v"
    assert video_of({"text": "hi"}) is None
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
        sys.exit(0)
    try:
        main()
    except Exception as e:
        log(e)
        time.sleep(10)
        sys.exit(1)
