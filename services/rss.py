# -*- coding: utf-8 -*-
import time
import requests
import feedparser

from config import (
    DR_RSS_URL,
)

from database.db import get_db_connection
from database.settings import (
    get_indstilling,
    get_dr_antal,
    get_dr_interval_sekunder,
)


news_cache = {
    "timestamp": 0,
    "data": []
}


def reset_news_cache():
    global news_cache

    news_cache = {
        "timestamp": 0,
        "data": []
    }


# ============================================================
# RSS NYHEDER
# ============================================================

def hent_dr_nyheder():
    global news_cache

    now = time.time()

    conn = get_db_connection()

    try:
        vis_rss = str(get_indstilling(conn, "vis_rss", "1"))
        if vis_rss == "0":
            return []

        antal = get_dr_antal(conn)
        interval = get_dr_interval_sekunder(conn)
        rss_url = get_indstilling(conn, "rss_url", DR_RSS_URL)
        rss_label = get_indstilling(conn, "rss_label", "NYHEDER")
    finally:
        conn.close()

    if not rss_url:
        rss_url = DR_RSS_URL

    if (
        news_cache["data"]
        and now - news_cache["timestamp"] < interval
        and len(news_cache["data"]) >= antal
    ):
        return news_cache["data"][:antal]

    nyheder = []

    try:
        response = requests.get(
            rss_url,
            headers={
                "User-Agent": "Infoscreen/1.0"
            },
            timeout=5
        )

        response.raise_for_status()

        feed = feedparser.parse(
            response.content
        )

        prefix = f"{rss_label.strip()}: " if rss_label and rss_label.strip() else ""

        for entry in feed.entries[:antal]:
            titel = entry.get("title")

            if titel:
                nyheder.append(
                    f"++ {prefix}{titel} ++"
                )

    except Exception as error:
        print(
            f"Kunne ikke hente RSS ({rss_url}): {error}"
        )

        if news_cache["data"]:
            return news_cache["data"][:antal]

    news_cache = {
        "timestamp": now,
        "data": nyheder
    }

    return nyheder
