"""Следит за описанием Telegram-канала и присылает «было / стало».

Переменные окружения: BOT_TOKEN, CHAT_ID.
INTERVAL (необязательно) — проверять в цикле раз в N секунд.
"""
import json, os, time, urllib.parse, urllib.request
from html.parser import HTMLParser
from pathlib import Path

CHANNEL = "yrenci"
STATE = Path(__file__).with_name("state.json")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = False   # это действительно страница канала
        self.depth = 0       # вложенность внутри блока описания
        self.text = []

    def handle_starttag(self, tag, attrs):
        cls = (dict(attrs).get("class") or "").split()
        if "tgme_page_title" in cls:
            self.found = True
        if self.depth:
            if tag == "br":
                self.text.append("\n")
            elif tag == "div":
                self.depth += 1
        elif tag == "div" and "tgme_page_description" in cls:
            self.depth = 1

    def handle_endtag(self, tag):
        if self.depth and tag == "div":
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.text.append(data)


def parse(html):
    page = Page()
    page.feed(html)
    if not page.found:
        raise RuntimeError("Страница канала не распознана")
    return "".join(page.text).strip()


def fetch():
    req = urllib.request.Request(f"https://t.me/{CHANNEL}",
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return parse(r.read().decode("utf-8"))


def send(text):
    data = urllib.parse.urlencode({
        "chat_id": os.environ["CHAT_ID"],
        "text": text,
        "disable_web_page_preview": "true",
    }).encode()
    url = f"https://api.telegram.org/bot{os.environ['BOT_TOKEN']}/sendMessage"
    urllib.request.urlopen(url, data, timeout=30).close()


def check():
    new = fetch()
    old = json.loads(STATE.read_text("utf-8"))["text"] if STATE.exists() else None
    if new == old:
        return
    empty = "(пусто)"
    if old is None:
        send(f"Начал следить за @{CHANNEL}. Сейчас в описании:\n\n{new or empty}")
    else:
        send(f"Описание @{CHANNEL} изменилось\n\n"
             f"——— БЫЛО ———\n{old or empty}\n\n"
             f"——— СТАЛО ———\n{new or empty}")
    # сохраняем только после успешной отправки, чтобы не потерять изменение
    STATE.write_text(json.dumps({"text": new}, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    interval = int(os.environ.get("INTERVAL", 0))
    if not interval:
        check()
    while interval:
        try:
            check()
        except Exception as e:
            print("Ошибка:", e, flush=True)
        time.sleep(interval)
