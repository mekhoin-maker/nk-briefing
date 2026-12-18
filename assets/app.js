/* 북한 브리핑 — 화면 그리기
   data/menus.json(메뉴·정보원), data/news.json(자동 수집 기사), data/brief.json(오늘의 브리핑)을 읽어 그립니다. */
(function () {
  "use strict";
  var state = { menus: [], news: [], updated: null, brief: null, reports: [], lang: "all", scope: "all", query: "" };
  var main = document.getElementById("main");

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function safeUrl(u) { return /^https?:\/\//i.test(u || "") ? u : null; }
  function fmtDate(ts) {
    if (!ts) return "";
    var d = new Date(ts * 1000);
    return d.toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }
  function getJSON(path) {
    return fetch(path, { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error(path);
      return r.json();
    });
  }

  function newsList(items, limit) {
    if (!items.length) {
      return '<p class="empty">' + (state.updated
        ? "조건에 맞는 기사가 없습니다."
        : "아직 수집된 기사가 없습니다. GitHub Actions에서 '뉴스 자동 수집'을 한 번 실행하면 채워집니다.") + "</p>";
    }
    return '<ul class="news">' + items.slice(0, limit || items.length).map(function (it) {
      var url = safeUrl(it.link);
      var t = esc(it.title_ko || it.title);
      var h = "<li>" + (url ? '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + t + "</a>" : t);
      if (it.title_ko) h += '<span class="orig"><span class="badge">AI 번역</span>' + esc(it.title) + "</span>";
      if (it.summary_ko) h += '<span class="sum">' + esc(it.summary_ko) + "</span>";
      return h + '<span class="meta">' + esc(it.source) + " · " + esc(fmtDate(it.published)) + "</span></li>";
    }).join("") + "</ul>";
  }

  function filtered(menuId) {
    var q = state.query.trim().toLowerCase();
    return state.news.filter(function (it) {
      if (menuId && (it.menus || []).indexOf(menuId) < 0) return false;
      if (state.lang !== "all" && it.lang !== state.lang) return false;
      if (q && (it.title + " " + (it.title_ko || "") + " " + (it.summary_ko || "")).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
  }

  function reportList(items, limit) {
    if (!items.length) return '<p class="empty">아직 등록된 보고서가 없습니다.</p>';
    return '<ul class="news reports">' + items.slice(0, limit || items.length).map(function (r) {
      var url = safeUrl(r.link);
      var t = esc(r.title_ko || r.title);
      var h = '<li><span class="rtag">' + esc(r.type || "보고서") + "</span>" +
        (url ? '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + t + "</a>" : t);
      if (r.title_ko && r.title_ko !== r.title) h += '<span class="orig">' + esc(r.title) + "</span>";
      if (r.summary_ko) h += '<span class="sum">' + esc(r.summary_ko) + "</span>";
      return h + '<span class="meta">' + esc(r.org) + " · " + esc(r.scope || "") + " · " + esc(r.date || "") + "</span></li>";
    }).join("") + "</ul>";
  }

  function reportsFiltered(topic) {
    var q = state.query.trim().toLowerCase();
    return state.reports.filter(function (r) {
      if (topic && (r.topics || []).indexOf(topic) < 0) return false;
      if (state.scope !== "all" && r.scope !== state.scope) return false;
      if (q && (r.title + " " + (r.title_ko || "") + " " + (r.summary_ko || "") + " " + r.org).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
  }

  function scopeBar() {
    var opts = [["all", "전체"], ["국내", "국내 연구소"], ["해외", "해외 연구소"]];
    return '<div class="toolbar" role="group" aria-label="연구소 구분">' + opts.map(function (o) {
      return '<button type="button" data-scope="' + o[0] + '" aria-pressed="' + (state.scope === o[0]) + '">' + o[1] + "</button>";
    }).join("") + "</div>";
  }

  function sources(menu) {
    return menu.groups.map(function (g) {
      return '<div class="group"><p>' + esc(g.label) + '</p><div class="chips">' +
        g.items.map(function (s) {
          var url = safeUrl(s.url);
          if (s.blocked) return '<span class="chip off" title="국내 접속 차단">' + esc(s.name) + "</span>";
          if (url) return '<a class="chip" href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(s.name) + " ↗</a>";
          return '<span class="chip">' + esc(s.name) + "</span>";
        }).join("") + "</div></div>";
    }).join("");
  }

  function toolbar() {
    var opts = [["all", "전체"], ["ko", "국내 매체"], ["en", "해외 매체"]];
    return '<div class="toolbar" role="group" aria-label="언어">' + opts.map(function (o) {
      return '<button type="button" data-lang="' + o[0] + '" aria-pressed="' + (state.lang === o[0]) + '">' + o[1] + "</button>";
    }).join("") + "</div>";
  }

  function renderHome() {
    var b = state.brief || { lines: [] };
    var html = '<div class="grid">';
    var modeLabel = b.mode === "claude" ? "Claude가 기사를 읽고 매일 작성" : b.mode === "ai" ? "AI가 최근 24시간 기사를 요약" : (b.date ? "최근 24시간 기사에서 많이 나온 키워드 기준" : "");
    html += '<section class="card wide brief"><h2>오늘의 브리핑 <span class="date">' + esc(b.date || "") + "</span></h2><ol>" +
      (b.lines || []).map(function (l) { return "<li>" + esc(l) + "</li>"; }).join("") + "</ol>";
    if (b.keywords && b.keywords.length) {
      html += '<div class="kw"><span class="kw-label">오늘의 키워드</span>' + b.keywords.map(function (k) {
        return '<button type="button" class="kw-chip" data-kw="' + esc(k.word) + '">' + esc(k.word) + " <b>" + esc(k.count) + "</b></button>";
      }).join("") + "</div>";
    }
    if (modeLabel) html += '<p class="brief-note">' + esc(modeLabel) + (b.mode === "ai" || b.mode === "claude" ? " · 자동 작성이라 오류가 있을 수 있습니다" : "") + "</p>";
    html += "</section>";
    html += '<section class="card wide"><h2>최신 기사</h2>' + toolbar() + newsList(filtered(null), 15) + "</section>";
    html += '<section class="card wide"><h2>최신 보고서·논문 <a href="#/analysis">전체 보기 →</a></h2>' + reportList(reportsFiltered(null), 5) + "</section>";
    state.menus.forEach(function (m) {
      if (["home", "archive"].indexOf(m.id) >= 0) return;
      html += '<section class="card"><h2>' + esc(m.name) + ' <a href="#/' + m.id + '">더 보기 →</a></h2>' +
        newsList(filtered(m.id), 5) + "</section>";
    });
    var home = state.menus.filter(function (m) { return m.id === "home"; })[0];
    if (home) html += '<section class="card wide"><h2>뉴스를 가져오는 매체</h2>' + sources(home) + "</section>";
    return html + "</div>";
  }

  function renderMenu(m) {
    var html = '<div class="page-head"><h1>' + esc(m.name) + "</h1><p>" + esc(m.desc) + '</p><div class="pills">' +
      m.subs.map(function (s) { return '<span class="pill">' + esc(s) + "</span>"; }).join("") + "</div></div>";
    html += '<div class="grid">';
    if (m.id === "media") {
      html += '<p class="note card wide">북한 관영매체 원문 사이트는 국내에서 접속이 차단되어 있어 링크하지 않습니다. 이 메뉴는 국내외 언론이 전한 관영매체 보도를 모아 보여줍니다.</p>';
    }
    if (m.id === "analysis") {
      html += '<section class="card wide"><h2>최신 보고서·논문</h2>' + scopeBar() + reportList(reportsFiltered(null)) + "</section>";
    } else if (m.id !== "archive" && m.id !== "media") {
      var rel = reportsFiltered(m.id);
      if (rel.length) html += '<section class="card wide"><h2>관련 보고서 <a href="#/analysis">전체 보기 →</a></h2>' + reportList(rel, 4) + "</section>";
    }
    if (m.id !== "archive") {
      html += '<section class="card wide"><h2>기사</h2>' + toolbar() + newsList(filtered(m.id), 60) + "</section>";
    }
    html += '<section class="card wide"><h2>정보원</h2>' + sources(m) + "</section>";
    return html + "</div>";
  }

  function render() {
    var id = (location.hash.replace(/^#\/?/, "") || "home");
    var menu = state.menus.filter(function (m) { return m.id === id; })[0] || state.menus[0];
    document.querySelectorAll("#nav a").forEach(function (a) {
      if (a.dataset.id === menu.id) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    main.innerHTML = menu.id === "home" ? renderHome() : renderMenu(menu);
    document.title = (menu.id === "home" ? "" : menu.name + " · ") + "북한 브리핑";
  }

  main.addEventListener("click", function (e) {
    var kw = e.target.closest("button[data-kw]");
    if (kw) {
      state.query = kw.dataset.kw;
      document.getElementById("q").value = state.query;
      render();
      return;
    }
    var sc = e.target.closest("button[data-scope]");
    if (sc) { state.scope = sc.dataset.scope; render(); return; }
    var btn = e.target.closest("button[data-lang]");
    if (!btn) return;
    state.lang = btn.dataset.lang;
    render();
  });
  document.getElementById("q").addEventListener("input", function (e) {
    state.query = e.target.value;
    render();
  });
  window.addEventListener("hashchange", function () { render(); window.scrollTo(0, 0); });

  Promise.all([
    getJSON("data/menus.json"),
    getJSON("data/news.json").catch(function () { return { items: [] }; }),
    getJSON("data/brief.json").catch(function () { return null; }),
    getJSON("data/reports.json").catch(function () { return { items: [] }; })
  ]).then(function (r) {
    state.reports = (r[3].items || []).slice().sort(function (a, b) { return String(b.date).localeCompare(String(a.date)); });
    state.menus = r[0].menus;
    state.news = r[1].items || [];
    state.updated = r[1].updated;
    state.brief = r[2];
    document.getElementById("nav").innerHTML = state.menus.map(function (m) {
      return '<a href="#/' + m.id + '" data-id="' + m.id + '">' + esc(m.name) + "</a>";
    }).join("");
    document.getElementById("updated").textContent = state.updated ? "기사 업데이트: " + fmtDate(state.updated) : "";
    render();
  }).catch(function () {
    main.innerHTML = '<p class="empty">데이터를 불러오지 못했습니다. 파일을 직접 열었다면 README의 "내 컴퓨터에서 미리 보기"를 따라 주세요.</p>';
  });
})();
