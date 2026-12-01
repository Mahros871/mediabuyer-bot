# -*- coding: utf-8 -*-
import os
import hashlib
import logging

import requests
from flask import Flask, request, abort

from lessons import LESSONS

# التوكن بيتقرا من متغير بيئة. متكتبوش في الكود ولا تبعته في شات.
TOKEN = os.environ["BOT_TOKEN"]
API = "https://api.telegram.org/bot" + TOKEN
# مسار وكلمة سر للـ webhook مشتقين من التوكن، فمحدش غير تليجرام يعرفهم
SECRET = hashlib.sha256(("hook:" + TOKEN).encode()).hexdigest()
BASE_URL = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("PUBLIC_URL")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("bot")
app = Flask(__name__)


def call(method, **payload):
    try:
        r = requests.post(API + "/" + method, json=payload, timeout=15)
        if not r.ok:
            log.warning("%s failed: %s", method, r.text[:200])
        return r
    except requests.RequestException as e:
        log.warning("%s error: %s", method, type(e).__name__)


def kb(rows):
    return {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in rows]}


def lesson_view(i):
    L = LESSONS[i]
    text = "📚 " + L["title"] + "\n\n" + L["text"]
    return text, kb([[("📝 اختبار صغير", "q:%d" % i)]])


def quiz_view(i):
    L = LESSONS[i]
    text = "📝 اختبار الدرس %d\n\n%s" % (i + 1, L["q"])
    rows = [[(opt, "a:%d:%d" % (i, j))] for j, opt in enumerate(L["options"])]
    return text, kb(rows)


def answer_view(i, j):
    L = LESSONS[i]
    ok = (j == L["answer"])
    if ok:
        text = "✅ إجابة صح! برافو."
    else:
        text = "❌ مش دقيقة. الإجابة الصح: " + L["options"][L["answer"]]
    if i + 1 < len(LESSONS):
        buttons = [[("➡️ الدرس التالي", "l:%d" % (i + 1))]]
    else:
        text += "\n\n🎉 خلصت الـ 7 دروس! دلوقتي جرب تطبق على منتج حقيقي بميزانية صغيرة."
        buttons = [[("🔁 ابدأ من الأول", "l:0")]]
    return text, kb(buttons)


def start_view():
    text = (
        "أهلا بيك في بوت تعلم الميديا باينج 👋\n\n"
        "7 دروس قصيرة بالعربي، وبعد كل درس اختبار صغير.\n"
        "دوس على الزرار وابدأ."
    )
    return text, kb([[("🚀 ابدأ الدرس الأول", "l:0")]])


@app.route("/")
def home():
    return "ok"


@app.route("/hook/" + SECRET, methods=["POST"])
def hook():
    if request.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
        abort(403)
    upd = request.get_json(silent=True) or {}

    msg = upd.get("message")
    if msg and "chat" in msg:
        text, markup = start_view()
        call("sendMessage", chat_id=msg["chat"]["id"], text=text, reply_markup=markup)

    cb = upd.get("callback_query")
    if cb and cb.get("message"):
        chat_id = cb["message"]["chat"]["id"]
        data = cb.get("data", "")
        call("answerCallbackQuery", callback_query_id=cb["id"])
        try:
            parts = data.split(":")
            if parts[0] == "l":
                view = lesson_view(int(parts[1]))
            elif parts[0] == "q":
                view = quiz_view(int(parts[1]))
            elif parts[0] == "a":
                view = answer_view(int(parts[1]), int(parts[2]))
            else:
                view = start_view()
            call("sendMessage", chat_id=chat_id, text=view[0], reply_markup=view[1])
        except (ValueError, IndexError):
            pass
    return "ok"


def register_webhook():
    if not BASE_URL:
        log.warning("no public URL, webhook not set")
        return
    r = call(
        "setWebhook",
        url=BASE_URL.rstrip("/") + "/hook/" + SECRET,
        secret_token=SECRET,
        allowed_updates=["message", "callback_query"],
    )
    log.info("setWebhook status: %s", getattr(r, "status_code", None))


register_webhook()
