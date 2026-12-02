import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import requests

RSS_URL = "https://news.google.com/rss/search?q=%D9%86%D9%81%D8%B7+when:1h&hl=ar&gl=SA&ceid=SA:ar"
SEEN_FILE = Path("seen_ar.json")


def load_seen() -> set[str]:
    if SEEN_FILE.exists():
        try:
            return set(json.loads(SEEN_FILE.read_text(encoding="utf-8")))
        except Exception:
            return set()
    return set()


def save_seen(seen: set[str]) -> None:
    SEEN_FILE.write_text(json.dumps(list(seen)[-500:], ensure_ascii=False, indent=2), encoding="utf-8")


def fetch_arabic_oil_news() -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=1)
    seen = load_seen()
    items = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    resp = requests.get(RSS_URL, headers=headers, timeout=15)
    resp.raise_for_status()
    feed = feedparser.parse(resp.text)

    for entry in feed.entries:
        uid = entry.get("id") or entry.get("link") or entry.get("title", "").strip()
        title = entry.get("title", "").strip()
        if not uid or not title or uid in seen:
            continue

        pub_dt = None
        if entry.get("published_parsed"):
            pub_dt = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)

        if pub_dt is None or pub_dt >= cutoff:
            items.append({
                "title": title,
                "link": entry.get("link", ""),
                "published": entry.get("published", ""),
            })
            seen.add(uid)

    save_seen(seen)
    return items


def send_telegram(text: str) -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    chat_id = os.environ["TELEGRAM_CHAT_ID"].strip()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    for i in range(0, len(text), 4000):
        resp = requests.post(
            url,
            json={"chat_id": chat_id, "text": text[i:i + 4000], "disable_web_page_preview": True},
            timeout=15,
        )
        resp.raise_for_status()


def main() -> None:
    news = fetch_arabic_oil_news()
    if not news:
        print("Aucune nouvelle news sur cette tranche de 10 min.")
        return

    lines = ["🚨 أخبار النفط العاجلة (Google News - 1H)", ""]
    for n in news:
        lines.append(f"• {n['title']}")
        if n.get("link"):
            lines.append(f"  {n['link']}")

    send_telegram("\n".join(lines))
    print(f"{len(news)} nouvelle(s) news envoyée(s).")


if __name__ == "__main__":
    main()
