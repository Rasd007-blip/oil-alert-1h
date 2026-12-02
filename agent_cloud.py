import csv
import io
import os
from datetime import datetime, timedelta, timezone

import feedparser
import requests
import yfinance as yf

KEYWORDS = [
    "oil", "crude", "wti", "brent", "opec", "opep",
    "eia", "api", "tanker", "hormuz", "iran", "barrel", "pétrole", "brut"
]

EXCLUDE_KEYWORDS = ["palm oil", "soybean oil", "olive oil", "cooking oil"]

RSS_FEEDS = [
    "https://www.investing.com/rss/news_11.rss",
    "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19836391",
]

EIA_CSV_URLS = {
    "WTI (EIA Daily)": "https://raw.githubusercontent.com/datasets/oil-prices/main/data/wti-daily.csv",
    "Brent (EIA Daily)": "https://raw.githubusercontent.com/datasets/oil-prices/main/data/brent-daily.csv",
}


def get_eia_fallback() -> list[str]:
    results = []
    for label, url in EIA_CSV_URLS.items():
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            rows = list(csv.reader(io.StringIO(resp.text)))
            if len(rows) >= 2:
                last_date, last_price = rows[-1][0], rows[-1][1]
                results.append(f"- {label} : {last_price} $ (au {last_date})")
        except Exception:
            pass
    return results


def get_oil_market_snapshot() -> str:
    lines = ["📈 MARCHÉ PÉTROLE (1H)"]
    for label, ticker in [("WTI Crude", "CL=F"), ("Brent Crude", "BZ=F")]:
        try:
            df = yf.Ticker(ticker).history(period="2d", interval="1h")
            if len(df) >= 2:
                last_close = round(float(df["Close"].iloc[-1]), 2)
                prev_close = round(float(df["Close"].iloc[-2]), 2)
                diff = round(last_close - prev_close, 2)
                pct = round((diff / prev_close) * 100, 2)
                trend = "🟢 HAUSSE" if diff > 0 else ("🔴 BAISSE" if diff < 0 else "⚪ STABLE")
                lines.append(f"- {label} : {last_close} $ ({diff:+.2f} $ / {pct:+.2f}% sur 1h) → {trend}")
            else:
                lines.append(f"- {label} : données 1H indisponibles")
        except Exception as e:
            lines.append(f"- {label} : erreur ({e})")

    eia_lines = get_eia_fallback()
    if eia_lines:
        lines.append("")
        lines.append("🏛️ RÉFÉRENCE OFFICIELLE (US EIA)")
        lines.extend(eia_lines)

    return "\n".join(lines)


def fetch_recent_oil_news(hours: int = 1) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    items = []
    seen_titles = set()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    for url in RSS_FEEDS:
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            feed = feedparser.parse(resp.text)
        except Exception:
            feed = feedparser.parse(url)

        for entry in feed.entries:
            title = entry.get("title", "").strip()
            summary = entry.get("summary", "").strip()
            haystack = f"{title} {summary}".lower()

            if not title or title in seen_titles:
                continue
            if any(ex in haystack for ex in EXCLUDE_KEYWORDS):
                continue
            if not any(kw in haystack for kw in KEYWORDS):
                continue

            pub_dt = None
            if entry.get("published_parsed"):
                pub_dt = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)

            if pub_dt is not None and pub_dt >= cutoff:
                seen_titles.add(title)
                items.append({
                    "title": title,
                    "link": entry.get("link", ""),
                })

    return items


def send_telegram(text: str) -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    chat_id = os.environ["TELEGRAM_CHAT_ID"].strip()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    resp = requests.post(
        url,
        json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
        timeout=15,
    )
    resp.raise_for_status()


def main() -> None:
    market = get_oil_market_snapshot()
    news = fetch_recent_oil_news(hours=1)

    lines = ["🛢️ ALERTE PÉTROLE 1H (CLOUD)", "", market, "", "📰 DERNIÈRES NEWS (1H)"]
    if not news:
        lines.append("- Aucune nouvelle news pétrole publiée dans la dernière heure.")
    else:
        for n in news:
            lines.append(f"• {n['title']}")
            if n.get("link"):
                lines.append(f"  {n['link']}")

    send_telegram("\n".join(lines))
    print("Message envoyé sur Telegram.")


if __name__ == "__main__":
    main()
