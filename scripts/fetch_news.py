#!/usr/bin/env python3
"""RSS를 모아 data/news.json을 만듭니다.

저작권을 지키기 위해 제목, 링크, 날짜, 출처만 저장하고 기사 본문·요약은 저장하지 않습니다.
사용법:  python scripts/fetch_news.py
"""
import calendar
import json
import sys
import time
from pathlib import Path

import feedparser

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MAX_ITEMS = 400          # news.json에 남길 최대 기사 수
MAX_AGE_DAYS = 30        # 이보다 오래된 기사는 버림
USER_AGENT = "nk-briefing-bot/1.0 (+https://github.com)"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def entry_time(e):
    for key in ("published_parsed", "updated_parsed"):
        t = e.get(key)
        if t:
            return calendar.timegm(t)
    return None


def classify(title, menus, default_menu):
    found = []
    low = title.lower()
    for m in menus:
        for kw in m.get("keywords", []):
            if kw.lower() in low:
                found.append(m["id"])
                break
    if default_menu and default_menu not in found:
        found.insert(0, default_menu)
    return found


def main():
    feeds_cfg = load("feeds.json")
    menus = load("menus.json")["menus"]
    nk_kw = [k.lower() for k in feeds_cfg.get("nk_keywords", [])]
    now = time.time()

    old = {}
    news_path = DATA / "news.json"
    if news_path.exists():
        try:
            for it in json.loads(news_path.read_text(encoding="utf-8")).get("items", []):
                old[it["link"]] = it
        except (ValueError, KeyError):
            pass

    items = dict(old)
    report = []
    for f in feeds_cfg["feeds"]:
        if not f.get("enabled", True):
            continue
        try:
            parsed = feedparser.parse(f["url"], agent=USER_AGENT)
        except Exception as exc:  # 네트워크 오류 등
            report.append(f"[실패] {f['name']}: {exc}")
            continue
        if parsed.bozo and not parsed.entries:
            report.append(f"[실패] {f['name']}: 피드를 읽지 못함 ({parsed.get('bozo_exception')})")
            continue
        added = 0
        for e in parsed.entries:
            title = " ".join((e.get("title") or "").split())
            link = e.get("link")
            if not title or not link:
                continue
            if f.get("require_keyword") and not any(k in title.lower() for k in nk_kw):
                continue
            ts = entry_time(e) or now
            if now - ts > MAX_AGE_DAYS * 86400:
                continue
            if link in items:   # 이미 있는 기사는 처음 저장한 내용을 유지
                continue
            added += 1
            items[link] = {
                "title": title,
                "link": link,
                "source": f["name"],
                "lang": f.get("lang", "ko"),
                "published": int(ts),
                "menus": classify(title, menus, f.get("menu")),
            }
        report.append(f"[성공] {f['name']}: {len(parsed.entries)}건 읽음, 새 기사 {added}건")

    cutoff = now - MAX_AGE_DAYS * 86400
    kept = [it for it in items.values() if it["published"] >= cutoff]
    kept.sort(key=lambda it: it["published"], reverse=True)
    kept = kept[:MAX_ITEMS]

    news_path.write_text(json.dumps({"updated": int(now), "items": kept}, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    print("\n".join(report))
    print(f"총 {len(kept)}건 저장")
    return 0


if __name__ == "__main__":
    sys.exit(main())
