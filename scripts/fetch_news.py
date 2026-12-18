#!/usr/bin/env python3
"""RSS를 모아 data/news.json을 만들고, 오늘의 브리핑(data/brief.json)을 자동으로 씁니다.

- 저작권을 위해 기사 본문·발췌문은 저장하지 않습니다(제목, 링크, 날짜, 출처만 저장).
- ANTHROPIC_API_KEY가 있으면: 영문 기사 → 한글 제목·한 줄 요약, AI가 쓴 3줄 브리핑
- data/claude.json이 있으면(Claude가 매일 작성): 그 브리핑과 번역을 우선 사용
- 없으면: 가장 많이 등장한 키워드와 대표 기사로 브리핑(무료 모드)
사용법:  python scripts/fetch_news.py
"""
import calendar
import datetime as dt
import html
import json
import re
import sys
import time
from pathlib import Path

import feedparser

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MAX_ITEMS = 400            # news.json에 남길 최대 기사 수
MAX_AGE_DAYS = 30          # 이보다 오래된 기사는 버림
TRANSLATE_PER_RUN = 60     # 한 번 실행에 번역할 최대 영문 기사 수 (비용 상한)
BRIEF_HOURS = 24           # 브리핑에 쓰는 최근 기사 범위
USER_AGENT = "nk-briefing-bot/1.0 (+https://github.com)"
KST = dt.timezone(dt.timedelta(hours=9))


def load(name, default=None):
    p = DATA / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return default


def save(name, obj):
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def entry_time(e):
    for key in ("published_parsed", "updated_parsed"):
        t = e.get(key)
        if t:
            return calendar.timegm(t)
    return None


def clean(text, limit=500):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return " ".join(text.split())[:limit]


def classify(title, menus, default_menu):
    found = []
    low = title.lower()
    for m in menus:
        if any(kw.lower() in low for kw in m.get("keywords", [])):
            found.append(m["id"])
    if default_menu and default_menu not in found:
        found.insert(0, default_menu)
    return found


def display_title(it):
    return it.get("title_ko") or it["title"]


# ---------- 1. RSS 수집 ----------
def collect(feeds_cfg, menus, items, now):
    nk_kw = [k.lower() for k in feeds_cfg.get("nk_keywords", [])]
    snippets = {}
    report = []
    for f in feeds_cfg["feeds"]:
        if not f.get("enabled", True):
            continue
        try:
            parsed = feedparser.parse(f["url"], agent=USER_AGENT)
        except Exception as exc:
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
            snippets[link] = clean(e.get("summary") or e.get("description"))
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
    return snippets, report


# ---------- 2. 영문 기사 번역·요약 (AI 모드) ----------
def translate_english(kept, snippets, menus, report):
    todo = [it for it in kept if it["lang"] != "ko" and not it.get("title_ko")][:TRANSLATE_PER_RUN]
    done = 0
    for i in range(0, len(todo), 15):
        chunk = todo[i:i + 15]
        batch = [{"id": str(n), "title": it["title"], "snippet": snippets.get(it["link"], "")}
                 for n, it in enumerate(chunk)]
        try:
            res = ai.translate(batch)
        except RuntimeError as exc:
            report.append(f"[번역 실패] {exc}")
            break
        for n, it in enumerate(chunk):
            if str(n) in res:
                it["title_ko"], it["summary_ko"] = res[str(n)]
                # 한글 제목으로 메뉴를 다시 분류해 정확도를 높임
                extra = classify(it["title_ko"], menus, None)
                it["menus"] = list(dict.fromkeys(it["menus"] + extra))
                done += 1
    if todo:
        report.append(f"[번역] 영문 기사 {done}/{len(todo)}건 한글로 번역")


# ---------- 2-1. Claude가 매일 써 둔 번역 반영 (data/claude.json) ----------
def apply_claude_translations(kept, menus, report):
    tr = (load("claude.json", {}) or {}).get("translations", {})
    n = 0
    for it in kept:
        t = tr.get(it["link"])
        if t and t.get("title_ko") and not it.get("title_ko"):
            it["title_ko"] = t["title_ko"]
            it["summary_ko"] = t.get("summary_ko", "")
            it["menus"] = list(dict.fromkeys(it["menus"] + classify(it["title_ko"], menus, None)))
            n += 1
    if n:
        report.append(f"[번역] Claude 번역 {n}건 반영")


# ---------- 3. 오늘의 키워드 ----------
def count_keywords(recent, kw_dict):
    counts = []
    for word, syns in kw_dict.items():
        n = 0
        hits = []
        for it in recent:
            text = (it["title"] + " " + it.get("title_ko", "")).lower()
            if any(s.lower() in text for s in syns):
                n += 1
                hits.append(it)
        if n:
            counts.append({"word": word, "count": n, "_hits": hits})
    counts.sort(key=lambda c: c["count"], reverse=True)
    return counts


# ---------- 4. 오늘의 브리핑 ----------
def rule_brief(top):
    """무료 모드: 상위 키워드마다 대표 기사 하나(한국어 우선, 가장 최근)."""
    lines, used = [], set()
    for c in top:
        hits = sorted(c["_hits"], key=lambda it: (it["lang"] != "ko" and not it.get("title_ko"), -it["published"]))
        for it in hits:
            if it["link"] in used:
                continue
            used.add(it["link"])
            lines.append(f"[{c['word']}·{c['count']}건] {display_title(it)} ({it['source']})")
            break
        if len(lines) == 3:
            break
    return lines


def make_brief(kept, now, report):
    old = load("brief.json", {}) or {}
    if old.get("manual"):
        report.append("[브리핑] manual=true 라서 자동 작성을 건너뜀")
        return
    kw_dict = (load("keywords.json", {}) or {}).get("keywords", {})
    recent = [it for it in kept if now - it["published"] <= BRIEF_HOURS * 3600]
    if not recent:
        report.append("[브리핑] 최근 24시간 기사가 없어 이전 브리핑 유지")
        return
    counts = count_keywords(recent, kw_dict)
    top = counts[:10]
    keywords = [{"word": c["word"], "count": c["count"]} for c in top]

    mode, lines, date_label = "keyword", [], None
    cb = (load("claude.json", {}) or {}).get("brief") or {}
    if cb.get("lines") and now - cb.get("generated", 0) <= 30 * 3600:
        mode, lines, date_label = "claude", cb["lines"][:3], cb.get("date")
    elif ai.enabled():
        heads = [{"title": display_title(it), "source": it["source"],
                  "time": dt.datetime.fromtimestamp(it["published"], KST).strftime("%m/%d %H:%M")}
                 for it in recent[:120]]
        try:
            lines = ai.brief(heads, [k["word"] for k in keywords])
            mode = "ai"
        except RuntimeError as exc:
            report.append(f"[브리핑 AI 실패 → 무료 모드로 작성] {exc}")
    if len(lines) < 3:
        lines, mode, date_label = rule_brief(top), "keyword", None

    stamp = dt.datetime.fromtimestamp(now, KST)
    save("brief.json", {
        "_설명": "자동으로 작성됩니다. 직접 쓰고 싶으면 manual을 true로 바꾸고 lines를 고치세요. 다시 자동으로 돌리려면 false로.",
        "manual": False,
        "mode": mode,
        "date": date_label or f"{stamp.month}월 {stamp.day}일 {stamp.strftime('%H:%M')} 기준",
        "generated": int(now),
        "based_on": len(recent),
        "lines": lines,
        "keywords": keywords,
    })
    report.append(f"[브리핑] { {'ai': 'AI 요약으로', 'claude': 'Claude 브리핑으로'}.get(mode, '키워드 집계로') } 작성 (최근 24시간 기사 {len(recent)}건)")


def main():
    feeds_cfg = load("feeds.json")
    menus = load("menus.json")["menus"]
    now = time.time()

    items = {}
    for it in (load("news.json", {}) or {}).get("items", []):
        items[it["link"]] = it

    snippets, report = collect(feeds_cfg, menus, items, now)

    cutoff = now - MAX_AGE_DAYS * 86400
    kept = [it for it in items.values() if it["published"] >= cutoff]
    kept.sort(key=lambda it: it["published"], reverse=True)
    kept = kept[:MAX_ITEMS]

    apply_claude_translations(kept, menus, report)
    if ai.enabled():
        translate_english(kept, snippets, menus, report)
    else:
        report.append("[안내] ANTHROPIC_API_KEY가 없어 번역 없이 무료 모드로 실행")

    save("news.json", {"updated": int(now), "items": kept})
    make_brief(kept, now, report)

    print("\n".join(report))
    print(f"총 {len(kept)}건 저장")
    return 0


if __name__ == "__main__":
    sys.exit(main())
