"""Claude API로 영문 기사 번역·요약과 오늘의 브리핑을 만듭니다.

GitHub 저장소의 Secrets에 ANTHROPIC_API_KEY가 있을 때만 작동합니다.
키가 없으면 이 파일의 함수들은 호출되지 않고, 무료 모드(키워드 집계)로 브리핑을 만듭니다.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

API_URL = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com") + "/v1/messages"
MODEL = os.environ.get("NK_AI_MODEL", "claude-haiku-5-5")


def enabled():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _call(system, user, max_tokens=2000):
    body = json.dumps({
        "model": MODEL,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }).encode("utf-8")
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "content-type": "application/json",
        "x-api-key": os.environ["ANTHROPIC_API_KEY"],
        "anthropic-version": "2023-06-01",
    })
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.loads(r.read().decode("utf-8"))
            text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            m = re.search(r"\{.*\}", text, re.S)
            return json.loads(m.group(0)) if m else None
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"AI 호출 실패: {last}")


TRANSLATE_SYSTEM = """당신은 북한 관련 뉴스 편집자입니다. 영문 기사 제목을 한국 언론의 기사 제목처럼 자연스러운 한국어로 옮기고, 한국어 한 문장 요약을 씁니다.
규칙:
- 주어진 제목과 발췌문에 있는 사실만 씁니다. 추측이나 평가를 더하지 않습니다.
- 요약은 발췌문 문장을 그대로 옮기지 말고 자기 말로 다시 씁니다. 80자 이내.
- 발췌문이 없으면 제목만 보고 요약하되, 제목 이상의 내용을 만들지 않습니다.
- 인명·지명은 한국 언론 표기를 따릅니다 (Kim Jong Un→김정은, Pyongyang→평양).
- 반드시 JSON만 출력합니다: {"items":[{"id":"...","title_ko":"...","summary_ko":"..."}]}"""


def translate(batch):
    """batch: [{"id","title","snippet"}] → {id: (title_ko, summary_ko)}"""
    user = json.dumps({"items": batch}, ensure_ascii=False)
    out = _call(TRANSLATE_SYSTEM, user, max_tokens=4000) or {}
    result = {}
    for it in out.get("items", []):
        if it.get("id") and it.get("title_ko"):
            result[str(it["id"])] = (it["title_ko"].strip(), (it.get("summary_ko") or "").strip())
    return result


BRIEF_SYSTEM = """당신은 북한 뉴스 종합 사이트의 편집자입니다. 최근 24시간 기사 제목 목록을 보고 '오늘의 브리핑' 3줄을 씁니다.
규칙:
- 여러 매체가 다룬 주제, 중요도가 큰 주제를 우선합니다. 3줄은 서로 다른 주제여야 합니다.
- 각 줄은 한 문장, 70자 이내, 끝에 대표 출처를 (출처명) 형식으로 붙입니다.
- 목록에 있는 사실만 씁니다. 추측, 전망, 의견, 가치 판단을 넣지 않고 중립적인 보도체로 씁니다.
- 기사 제목을 그대로 베끼지 말고 자기 말로 정리합니다.
- 반드시 JSON만 출력합니다: {"lines":["...","...","..."]}"""


def brief(headlines, keywords):
    """headlines: [{"title","source","time"}], keywords: [str] → [line, line, line]"""
    user = json.dumps({"오늘의_키워드": keywords, "기사": headlines}, ensure_ascii=False)
    out = _call(BRIEF_SYSTEM, user, max_tokens=800) or {}
    lines = [str(l).strip() for l in out.get("lines", []) if str(l).strip()]
    return lines[:3]
