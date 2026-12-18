# 북한 브리핑: 북한 뉴스 종합 사이트

7개 메뉴(홈, 정치·군사, 경제·제재, 사회·문화, 북한 매체 읽기, 분석·데이터, 자료실)로 북한 관련 뉴스와 정보원을 모아 보여주는 사이트입니다.

- **비용 0원**: GitHub Pages(무료 호스팅)와 GitHub Actions(무료 자동 실행)만 씁니다.
- **뉴스 자동 수집**: 매시간 RSS를 읽어 기사 제목·링크·날짜·출처를 모으고, 제목 키워드로 메뉴를 나눕니다.
- **저작권**: 기사 본문과 요약은 저장하지 않고 원문 링크만 겁니다.

## 폴더 구성

| 파일 | 하는 일 | 직접 고치나요? |
|---|---|---|
| `index.html`, `assets/` | 화면(디자인·동작) | 디자인을 바꿀 때만 |
| `data/menus.json` | 메뉴 이름, 설명, 세부 메뉴, 분류 키워드, 정보원 링크 | ✔ 자주 |
| `data/feeds.json` | 자동 수집할 RSS 목록 | ✔ 가끔 |
| `data/brief.json` | 홈의 '오늘의 브리핑' (자동 작성) | ✘ (직접 쓰고 싶을 때만) |
| `data/keywords.json` | '오늘의 키워드'를 셀 단어 사전 | ✔ 가끔 |
| `data/news.json` | 수집된 기사 (자동 생성) | ✘ |
| `scripts/fetch_news.py`, `scripts/ai.py` | 수집 · 번역 · 브리핑 프로그램 | ✘ |
| `.github/workflows/update-news.yml` | 매시간 수집을 돌리는 설정 | ✘ |

## 사이트 여는 방법 (처음 한 번, 약 20분)

1. **GitHub 가입**: https://github.com 에서 계정을 만듭니다.
2. **저장소 만들기**: 오른쪽 위 `+` → `New repository`를 누릅니다. 이름(예: `nk-briefing`)을 넣고 **Public**으로 만듭니다. 무료 Pages는 공개 저장소에서 쓸 수 있습니다.
3. **파일 올리기**: 저장소 화면에서 `Add file` → `Upload files`를 누르고, 압축을 푼 폴더 **안의 내용 전체**를 끌어다 놓은 뒤 `Commit changes`를 누릅니다.
   - `.github` 폴더는 숨김 폴더라 끌어다 놓기에서 빠질 수 있습니다. 빠졌다면 `Add file` → `Create new file`에서 이름을 `.github/workflows/update-news.yml`로 적고, 같은 파일의 내용을 붙여 넣으세요.
4. **쓰기 권한 주기**: `Settings` → `Actions` → `General` → 맨 아래 `Workflow permissions`에서 **Read and write permissions**를 고르고 저장합니다. 수집 결과를 저장하려면 이 권한이 필요합니다.
5. **사이트 공개**: `Settings` → `Pages` → `Source`를 **Deploy from a branch**, Branch를 `main` / `/(root)`로 고르고 저장합니다. 1~2분 뒤 `https://<아이디>.github.io/nk-briefing/` 주소가 나옵니다.
6. **첫 수집 돌리기**: `Actions` 탭 → `뉴스 자동 수집` → `Run workflow`를 누릅니다. 끝나면(약 1분) 사이트를 새로 고칩니다. 그다음부터는 매시간 자동으로 돕니다.
7. **수집 결과 확인**: 실행 기록을 열면 피드마다 `[성공]` 또는 `[실패]`가 찍혀 있습니다. `[실패]`가 난 피드는 `data/feeds.json`에서 주소를 고치거나 `"enabled": false`로 꺼 두세요.

## 오늘의 브리핑 · 번역 (자동)

매시간 수집할 때 브리핑도 새로 씁니다. 두 가지 모드가 있어요.

| 모드 | 조건 | 브리핑 | 영문 기사 |
|---|---|---|---|
| 무료 모드 | 설정 없음 | 최근 24시간 기사 제목에서 많이 나온 키워드 상위 3개와 대표 기사 | 영어 제목 그대로 |
| AI 모드 | `ANTHROPIC_API_KEY` 등록 | Claude가 쓴 3줄 요약 | 한글 제목 + 한 줄 요약 |

### AI 모드 켜기
1. https://console.anthropic.com 에 가입하고, Billing에서 크레딧을 충전합니다. 사용한 만큼 돈이 나가니 **Limits에서 월 사용 한도를 꼭 정해 두세요.**
2. **API Keys → Create Key**로 키를 만들고 복사합니다. 키는 비밀번호와 같으니 다른 곳에 붙여 넣거나 남에게 보여주지 마세요.
3. GitHub 저장소 → **Settings → Secrets and variables → Actions → New repository secret**을 누릅니다.
4. Name에 `ANTHROPIC_API_KEY`를 적고, Secret에 복사한 키를 붙여 넣은 뒤 **Add secret**을 누릅니다.
5. 다음 수집부터 AI 모드로 바뀝니다. 바로 보고 싶으면 Actions에서 **Run workflow**를 누르세요.

비용을 줄이는 설정은 `scripts/fetch_news.py` 위쪽에 있습니다. 한 번에 번역할 기사 수를 정하는 `TRANSLATE_PER_RUN`을 조정하세요.

### 브리핑을 직접 쓰고 싶을 때
`data/brief.json`에서 `"manual": false`를 `true`로 바꾸고 `lines`를 고치세요. 다시 자동으로 돌리려면 `false`로 바꾸면 됩니다.

### 저작권
기사 본문과 발췌문은 저장하지 않습니다. AI는 RSS에 공개된 짧은 발췌문을 그 자리에서 읽고 자기 말로 한 줄 요약만 남깁니다.

## 매일 운영하기

- **오늘의 브리핑**: 자동으로 작성됩니다(위 설명 참고).
- **메뉴·정보원 바꾸기**: `data/menus.json`에서 바꿉니다.
  - `keywords`: 기사 제목에 이 단어가 있으면 해당 메뉴로 분류됩니다. 한국어와 영어를 함께 넣으세요.
  - `groups.items`: 정보원 링크입니다. `"url": null`이면 링크 없이 이름만, `"blocked": true`이면 점선(접속 차단)으로 보입니다.
- **RSS 추가**: `data/feeds.json`의 `feeds`에 한 줄을 추가합니다.
  - 북한 전문매체가 아니라 모든 기사가 나오는 종합지 피드라면 `"require_keyword": true`를 넣으세요. 그러면 북한 관련 기사만 가져옵니다.
  - 매체 홈페이지 맨 아래의 'RSS' 안내 페이지에서 주소를 찾을 수 있습니다.

## 내 컴퓨터에서 미리 보기

`index.html`을 더블클릭하면 데이터를 못 읽습니다. 폴더에서 아래 명령을 실행하세요.

```
python -m http.server 8000
```

그다음 브라우저로 http://localhost:8000 을 엽니다. 수집을 직접 돌리려면 먼저 `pip install feedparser`로 설치한 뒤 `python scripts/fetch_news.py`를 실행합니다.

## 피드 주소 상태 (2026년 12월 기준)

`data/feeds.json`의 `checked` 값을 보세요.

- `confirmed`: 주소를 확인했거나 실제 수집에 성공한 피드입니다.
- `unverified`: 해당 매체가 흔히 쓰는 주소 형식으로 넣은 피드입니다. 통일뉴스, Guardian이 여기에 해당합니다. 실행 로그에서 `[실패]`가 나면 각 사이트의 RSS 안내 페이지에서 정확한 주소를 찾아 바꿔 주세요.

## 꼭 지킬 것

- **북한 관영매체 원문 사이트**(조선중앙통신, 로동신문 등)는 국내 접속이 차단되어 있어 링크하지 않았습니다. 관련 법 개정이 논의되고 있으니, 링크를 추가하기 전에 그 시점의 법 상황을 확인하세요.
- **기사 본문 전재 금지**: 제목·링크 수준의 수집이 일반적인 범위입니다. 요약문을 직접 써서 올릴 때는 원문 문장을 그대로 옮기지 마세요.
- 특정 매체가 수집 중단을 요청하면 `feeds.json`에서 해당 피드를 끄세요.

## 다음 단계로 해볼 만한 것

- **도메인 연결**: 원하는 주소를 산 뒤(연 1~2만 원), `Settings` → `Pages` → `Custom domain`에 입력합니다.
- **방문자 통계**: Google Analytics나 Cloudflare Web Analytics 코드를 `index.html`에 넣습니다.
- **데이터 메뉴 키우기**: 미사일 발사 기록이나 남북 비교 통계를 `data/` 아래에 JSON으로 쌓고 차트로 보여줍니다.
