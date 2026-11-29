"use strict";

const $ = (id) => document.getElementById(id);
let OPTIONS = null;
let STATE = null;
let busy = false;
let lastStoryLen = 0;

async function api(path, body) {
  const opt = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  };
  const res = await fetch(path, opt);
  const data = await res.json().catch(() => ({ error: "응답을 읽지 못했어요." }));
  if (!res.ok) throw new Error(data.error || "오류가 났어요.");
  return data;
}

function show(screen) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.remove("active"));
  $("screen-" + screen).classList.add("active");
  window.scrollTo(0, 0);
}

function toast(msg, ms = 3500) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(t._h);
  t._h = setTimeout(() => t.classList.add("hidden"), ms);
}

function openModal(html) {
  $("modal-body").innerHTML = html;
  $("modal").classList.remove("hidden");
}
let afterModal = null;  // 창을 닫은 뒤에 할 일 (문제 풀이 결과를 읽는 동안 전투 시간이 흐르지 않게)
function closeModal() {
  $("modal").classList.add("hidden"); document.querySelector(".modal-box").classList.remove("wide");
  if (afterModal) { const f = afterModal; afterModal = null; f(); }
}
$("modal-close").onclick = closeModal;
$("modal").addEventListener("click", (e) => { if (e.target.id === "modal") closeModal(); });

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const won = (n) => Number(n || 0).toLocaleString("ko-KR");

/* ---------------- 시작 ---------------- */
async function init() {
  OPTIONS = await api("/api/options");
  const { characters } = await api("/api/characters");
  let last = characters.find((c) => !c.broken && c.phase !== "dead");
  if (!last) {
    const saves = await api("/api/saves");  // 인물별 저장이 생기기 전의 자동 저장
    const auto = saves.find((s) => s.slot === "auto" && !s.empty);
    if (auto && auto.phase !== "dead") last = auto;
  }
  $("btn-continue").classList.toggle("hidden", !last);
  if (last) {
    CONTINUE_SLOT = last.slot;
    $("btn-continue").textContent = `이어서 하기 — ${last.name}`;
    $("btn-continue").title = `${last.date} · ${last.location}`;
  }
  const st = await api("/api/state");
  if (st.phase && st.phase !== "none") { STATE = st; }
}

let CONTINUE_SLOT = null;
$("btn-continue").onclick = async () => {
  try { lastStoryLen = 0; render(await api("/api/load", { slot: CONTINUE_SLOT })); show("game"); } catch (e) { toast(e.message); }
};
$("btn-new").onclick = () => { buildCreate(); show("create"); };
$("btn-load-title").onclick = () => openSaves(false);
$("btn-settings-title").onclick = openSettings;

/* ---------------- 캐릭터 생성 ---------------- */
let chosenTraits = new Set();

function opt(v, label) { return `<option value="${esc(v)}">${esc(label ?? v)}</option>`; }

function buildCreate() {
  $("create-error").textContent = "";
  $("f-region").innerHTML = OPTIONS.regions.map((r) => opt(r.id, r.label)).join("");
  $("f-family").innerHTML = OPTIONS.family_types.map((f) => opt(f.id)).join("");
  $("f-childhood").innerHTML = OPTIONS.childhood.map((c) => opt(c)).join("");
  const updDesc = () => {
    $("region-desc").textContent = OPTIONS.regions.find((r) => r.id === $("f-region").value).desc;
    $("family-desc").textContent = OPTIONS.family_types.find((f) => f.id === $("f-family").value).desc;
  };
  $("f-region").onchange = updDesc;
  $("f-family").onchange = updDesc;
  updDesc();
  $("f-gender").onchange = buildAppearance;
  buildAppearance();

  // 성격
  const axes = { 도덕: ["무자비", "도리를 지킴"], 야망: ["소박함", "천하를 꿈꿈"], 충성: ["제 이익 우선", "한번 섬기면 끝까지"], 사교: ["홀로 지냄", "사람을 좋아함"], 대담: ["신중", "대담"] };
  $("personality").innerHTML = OPTIONS.personality_axes.map((a) => `
    <div class="slider"><span>${a}</span><input type="range" min="0" max="100" value="50" data-axis="${a}">
    <span class="ends">${axes[a][0]} ↔ ${axes[a][1]}</span></div>`).join("");

  // 특성
  chosenTraits = new Set();
  const tdiv = $("traits");
  tdiv.innerHTML = OPTIONS.traits.map((t) => `<span class="trait" data-t="${esc(t)}">${esc(t)}</span>`).join("");
  tdiv.querySelectorAll(".trait").forEach((el) => {
    el.onclick = () => {
      const t = el.dataset.t;
      if (el.classList.contains("blocked")) return;
      if (chosenTraits.has(t)) chosenTraits.delete(t); else chosenTraits.add(t);
      refreshTraits();
    };
  });
  refreshTraits();

  // 능력치
  $("stats").innerHTML = OPTIONS.attrs.map((a) => `
    <div class="stat"><span>${a}</span><input type="range" min="0" max="100" value="70" data-attr="${a}">
    <input type="number" min="0" max="100" value="70" data-attr-num="${a}"></div>`).join("");
  $("stats").querySelectorAll("input").forEach((el) => {
    el.oninput = () => {
      const a = el.dataset.attr || el.dataset.attrNum;
      let v = Math.max(0, Math.min(100, parseInt(el.value || "0", 10)));
      $("stats").querySelector(`[data-attr="${a}"]`).value = v;
      $("stats").querySelector(`[data-attr-num="${a}"]`).value = v;
      refreshStats();
    };
  });
  refreshStats();
}

function refreshTraits() {
  const blocked = new Set();
  OPTIONS.contradictions.forEach(([a, b]) => {
    if (chosenTraits.has(a)) blocked.add(b);
    if (chosenTraits.has(b)) blocked.add(a);
  });
  document.querySelectorAll(".trait").forEach((el) => {
    el.classList.toggle("on", chosenTraits.has(el.dataset.t));
    el.classList.toggle("blocked", blocked.has(el.dataset.t) && !chosenTraits.has(el.dataset.t));
  });
}

function statValues() {
  const out = {};
  OPTIONS.attrs.forEach((a) => { out[a] = parseInt($("stats").querySelector(`[data-attr="${a}"]`).value, 10); });
  return out;
}
function refreshStats() {
  const total = Object.values(statValues()).reduce((x, y) => x + y, 0);
  const left = OPTIONS.stat_total_max - total;
  const el = $("stat-left");
  el.textContent = left >= 0 ? `(남은 점수 ${left})` : `(${-left}점 초과)`;
  el.classList.toggle("over", left < 0);
}

const APP_LABELS = {
  face_shape: "얼굴형", forehead: "이마", cheekbones: "볼", jawline: "턱", eyes: "눈", gaze: "시선",
  eyebrows: "눈썹", nose: "코", lips: "입", lip_habit: "버릇", skin: "피부", mark: "점·흉터",
  hair_color: "머리카락", hair_style: "머리 모양", beard: "수염", height: "키", physique: "체격", voice: "목소리",
};

function buildAppearance() {
  const g = $("f-gender").value;
  const F = OPTIONS.appearance;
  const fields = {
    face_shape: F.face_shape, forehead: F.forehead, cheekbones: F.cheekbones, jawline: F.jawline,
    eyes: F.eyes, gaze: F.gaze, eyebrows: F.eyebrows, nose: F.nose, lips: F.lips, lip_habit: F.lip_habit,
    skin: F.skin, mark: F.mark, hair_color: F.hair_color,
    hair_style: g === "female" ? F.hair_style_female : F.hair_style_male,
    height: g === "female" ? F.height_female : F.height_male,
    physique: F.physique, voice: F.voice,
  };
  if (g === "male") fields.beard = F.beard;
  $("app-fields").innerHTML = Object.entries(fields).map(([k, list]) => `
    <label>${APP_LABELS[k]}<select data-app="${k}">${list.map((v) => opt(v)).join("")}</select></label>`).join("");
  // 처음엔 무작위로 골라 둔다 (마음대로 바꿀 수 있음)
  $("app-fields").querySelectorAll("select").forEach((s) => { s.selectedIndex = Math.floor(Math.random() * s.options.length); });
}

$("btn-create-back").onclick = () => show("title");
$("btn-create-go").onclick = async () => {
  const appearance = {};
  $("app-fields").querySelectorAll("select").forEach((s) => { appearance[s.dataset.app] = s.value; });
  appearance.distinctive = $("f-distinctive").value;
  const personality = {};
  $("personality").querySelectorAll("input").forEach((el) => { personality[el.dataset.axis] = parseInt(el.value, 10); });
  const spec = {
    surname: $("f-surname").value, given: $("f-given").value, courtesy: $("f-courtesy").value,
    gender: $("f-gender").value,
    region: $("f-region").value, family_type: $("f-family").value,
    parents: $("f-parents").value, siblings: parseInt($("f-siblings").value || "0", 10),
    childhood: $("f-childhood").value, immortal: $("f-immortal").checked,    attributes: statValues(), personality, traits: [...chosenTraits], appearance,
  };
  $("create-error").textContent = "";
  $("btn-create-go").disabled = true;
  $("btn-create-go").textContent = "태어나는 중…";
  try {
    const view = await api("/api/new_game", spec);
    lastStoryLen = 0;
    $("story").innerHTML = "";
    show("game");
    render(view);
  } catch (e) {
    $("create-error").textContent = e.message;
  } finally {
    $("btn-create-go").disabled = false;
    $("btn-create-go").textContent = "세상에 태어나기";
  }
};

/* ---------------- 게임 화면 ---------------- */
function paragraphs(text) {
  return String(text || "").split(/\n\s*\n|\n/).filter((p) => p.trim()).map((p) => `<p>${esc(p.trim())}</p>`).join("");
}

function renderUsage(u) {
  if (!u) return;
  const el = $("usage");
  el.textContent = `AI 오늘 ${won(u.spent_krw)}원 / ${won(u.limit_krw)}원`;
  el.classList.toggle("warn", u.ratio >= 0.8);
}

function render(view) {
  STATE = view;
  renderUsage(view.usage);
  if (view.warn80) toast("오늘 AI 사용 한도의 80%를 넘었어요.", 5000);
  const s = view.status;
  if (s) {
    $("s-name").textContent = s.name;
    $("s-social").textContent = [s.social, s.occupation].filter(Boolean).join(" · ");
    $("s-date").textContent = s.date;
    $("s-time").textContent = s.time;
    $("s-location").textContent = s.location;
    $("s-seat").textContent = s.seat ? `${s.seat} 일대` : "";
    $("s-health").textContent = s.health;
    $("s-injuries").textContent = (s.injuries || []).join(", ");
    $("s-wealth").textContent = s.wealth === null ? "아직 집안 살림에 기대어 산다" : `${won(s.wealth)}전`;
    $("s-estate").textContent = s.estate || "";
    $("s-family").textContent = s.family || "";
  $("s-goal").textContent = s.goal || "";
  $("b-goal").classList.toggle("hidden", !s.goal);
    $("b-family").classList.toggle("hidden", !s.family);
    $("s-faction").textContent = s.faction;
    $("s-office").textContent = s.office || "없음";
    $("s-command").textContent = s.command || "없음";
    $("b-age").classList.toggle("hidden", s.age === null);
    $("s-age").textContent = s.age === null ? "" : `${s.age}세`;
    $("s-nearby").innerHTML = (s.nearby || []).map((n) => `<li>${esc(n)}</li>`).join("") || "<li>없음</li>";
  }
  const nt = $("notice");
  nt.textContent = view.notice || "";
  nt.classList.toggle("hidden", !view.notice);

  // 이야기
  const story = view.story || [];
  const box = $("story");
  box.innerHTML = story.map((e, i) => {
    const last = i === story.length - 1;
    const title = last && view.scene && view.scene.title ? `<div class="scene-title">${esc(view.scene.title)}</div>` : "";
    return `<div class="entry ${last ? "current" : "past"}">
      <div class="when">${esc(e.date)}</div>
      ${e.choice ? `<div class="picked">${esc(e.choice)}</div>` : ""}
      ${title}<div class="text">${paragraphs(e.text)}</div></div>`;
  }).join("");

  // 선택지
  const ch = $("choices");
  if (view.dead) {
    ch.innerHTML = `<div class="dead-box"><p>이 삶은 여기서 끝났습니다.</p>
      <button class="btn primary" onclick="openAfterlife()">사후 진실 · 열전</button>
      <button class="btn" onclick="openChronicle()">연대기 보기</button>
      <button class="btn primary" onclick="openSaves(false)">저장 파일 불러오기</button></div>`;
  } else if (view.quiz) {
    renderQuiz(view.quiz);
  } else {
    const choices = (view.scene && view.scene.choices) || [];
    ch.innerHTML = choices.map((c, i) => `<button class="choice" data-i="${i}" title="키보드 ${i + 1}"><span class="num">${"一二三四五"[i]}</span>${esc(c.text)}</button>`).join("");
    ch.querySelectorAll(".choice").forEach((b) => { b.onclick = () => choose(parseInt(b.dataset.i, 10)); });
  }
  startTimer(!view.dead && view.scene && view.scene.timer);
  const cur = box.querySelector(".entry.current");
  if (cur) {
    const smooth = lastStoryLen ? "smooth" : "auto";
    document.fonts.ready.then(() => cur.scrollIntoView({ behavior: smooth, block: "start" }));
  }
  lastStoryLen = story.length;
}

/* 긴급 선택: 제한 시간 (일시정지로 멈출 수 없음). 시간이 지나면 성격대로 움직인다. */
let timerHandle = null;
function startTimer(sec) {
  clearInterval(timerHandle);
  const t = $("timer");
  if (!sec) { t.classList.add("hidden"); return; }
  t.classList.remove("hidden");
  const bar = t.querySelector(".timer-bar"), txt = t.querySelector(".timer-text");
  const end = Date.now() + sec * 1000;
  const tick = () => {
    const left = Math.max(0, end - Date.now());
    bar.style.width = `${(left / (sec * 1000)) * 100}%`;
    txt.textContent = `${Math.ceil(left / 1000)}초`;
    if (left <= 0) {
      clearInterval(timerHandle);
      t.classList.add("hidden");
      choose(-1);
    }
  };
  tick();
  timerHandle = setInterval(tick, 100);
}

async function choose(i, force = false) {
  if (busy || !STATE || STATE.dead) return;
  clearInterval(timerHandle);
  $("timer").classList.add("hidden");
  busy = true;
  $("loading").classList.remove("hidden");
  $("choices").querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    const view = await api("/api/choose", { index: i, force });
    if (view.limit_reached) {
      showLimit(i, view.usage);
    } else {
      render(view);
    }
  } catch (e) {
    toast(e.message);
    $("choices").querySelectorAll("button").forEach((b) => (b.disabled = false));
  } finally {
    busy = false;
    $("loading").classList.add("hidden");
  }
}

// ---------- 9단계: Java 문제 ----------
function renderQuiz(q) {
  const ch = $("choices");
  ch.innerHTML = `<div class="quiz">
    <div class="quiz-head">⚔ 희박한 일에 몸을 던지려 한다 — 문제를 풀면 길이 열린다 <span class="desc">(다 맞히면 성공, 절반 넘게 맞히면 일부만 성공)</span></div>
    ${q.questions.map((x, i) => {
      let input;
      if (x.kind === "blank") {
        input = Array.from({ length: x.blanks }, (_, k) => `<label class="qblank">빈칸 ${k + 1} <input data-q="${i}" data-k="${k}" autocomplete="off" spellcheck="false"></label>`).join("");
      } else if (x.kind === "bug") {
        input = `<label class="qblank">줄 번호 <input data-q="${i}" data-k="0" autocomplete="off" inputmode="numeric"></label>`;
      } else {
        input = `<textarea data-q="${i}" rows="${x.kind === "code" ? 8 : 4}" spellcheck="false" placeholder="${x.kind === "code" ? "메서드 몸통을 쓰세요" : "출력되는 대로, 한 줄에 하나씩"}"></textarea>`;
      }
      return `<div class="qbox"><div class="qtitle">문제 ${i + 1} <span class="desc">· ${esc(x.topic_label)}</span></div>
        <div class="qprompt">${esc(x.prompt)}</div><pre class="code">${esc(x.code)}</pre>${input}</div>`;
    }).join("")}
    <div style="display:flex;justify-content:flex-end"><button class="btn primary" id="quiz-submit">답을 낸다</button></div></div>`;
  const first = ch.querySelector("input, textarea");
  if (first) setTimeout(() => first.focus(), 50);
  $("quiz-submit").onclick = submitQuiz;
}

async function submitQuiz() {
  if (busy) return;
  const n = STATE.quiz.questions.length;
  const answers = [];
  for (let i = 0; i < n; i++) {
    const q = STATE.quiz.questions[i];
    if (q.kind === "blank" || q.kind === "bug") {
      answers.push(Array.from(document.querySelectorAll(`input[data-q="${i}"]`)).map((el) => el.value));
    } else {
      answers.push(document.querySelector(`textarea[data-q="${i}"]`).value);
    }
  }
  busy = true;
  $("loading").classList.remove("hidden");
  $("quiz-submit").disabled = true;
  try {
    const view = await api("/api/quiz", { answers });
    render(view);
    if (view.quiz_result) {
      clearInterval(timerHandle);
      $("timer").classList.add("hidden");
      showQuizResult(view.quiz_result);
      afterModal = () => startTimer(!view.dead && view.scene && view.scene.timer);
    }
  } catch (e) {
    toast(e.message);
    $("quiz-submit").disabled = false;
  } finally {
    busy = false;
    $("loading").classList.add("hidden");
  }
}

function showQuizResult(r) {
  const cls = { success: "ok", partial: "half", fail: "bad" }[r.result];
  openModal(`<h3>문제 풀이 — <span class="qres ${cls}">${esc(r.label)}</span></h3><p class="hint">점수 ${r.score}점</p>
    ${r.items.map((x, i) => `<div class="qbox"><div class="qtitle">문제 ${i + 1} · ${esc(x.topic)} <span class="qres ${x.score >= 0.999 ? "ok" : x.score >= 0.5 ? "half" : "bad"}">${Math.round(x.score * 100)}점</span></div>
      <div class="desc">정답</div><pre class="code">${esc(x.right)}</pre><div class="desc">${esc(x.explain)}</div></div>`).join("")}`);
}

document.addEventListener("keydown", (e) => {
  if (!$("screen-game").classList.contains("active") || !$("modal").classList.contains("hidden")) return;
  if (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA" || (STATE && STATE.quiz)) return;
  const n = parseInt(e.key, 10);
  if (n >= 1 && n <= 5) choose(n - 1);
});

function showLimit(i, u) {
  openModal(`<h3>오늘의 AI 한도에 이르렀어요</h3>
    <p>오늘 AI 사용 요금이 <b>${won(u.spent_krw)}원</b>으로, 정해 둔 한도 <b>${won(u.limit_krw)}원</b>을 넘었어요.</p>
    <p>계속하면 오늘은 한도를 넘어 계속 요금이 나가요.</p>
    <div style="display:flex;gap:10px;justify-content:flex-end">
      <button class="btn" id="lim-stop">오늘은 여기까지 (저장)</button>
      <button class="btn primary" id="lim-go">계속하기</button></div>`);
  $("lim-go").onclick = async () => {
    await api("/api/limit", { action: "continue" });
    closeModal();
    choose(i, true);
  };
  $("lim-stop").onclick = async () => {
    await api("/api/limit", { action: "stop" });
    closeModal();
    toast("저장했어요. 내일 이어서 하세요.");
    show("title");
  };
}

/* ---------------- 메뉴 ---------------- */
$("btn-save").onclick = () => openSaves(true);
$("btn-map").onclick = openMap;
$("s-location").onclick = openMap;
$("s-location").style.cursor = "pointer";

/* ---------------- 지도 ---------------- */
async function openMap() {
  const m = await api("/api/map");
  const X = (lon) => (lon - 93) * 44, Y = (lat) => (43.5 - lat) * 50;
  const byId = Object.fromEntries(m.regions.map((r) => [r.id, r]));
  const line = (pts) => pts.map(([lo, la], i) => `${i ? "L" : "M"}${X(lo).toFixed(1)},${Y(la).toFixed(1)}`).join(" ");
  const roads = m.roads.map(([a, b]) => `<line x1="${X(byId[a].lon)}" y1="${Y(byId[a].lat)}" x2="${X(byId[b].lon)}" y2="${Y(byId[b].lat)}" class="road"/>`).join("");
  const rivers = Object.entries(m.rivers).map(([n, pts]) => `<path d="${line(pts)}" class="river"><title>${esc(n)}</title></path>`).join("");
  const riverNames = Object.entries(m.rivers).map(([n, pts]) => {
    const [lo, la] = pts[Math.floor(pts.length * 0.55)];
    return `<text x="${X(lo) + 6}" y="${Y(la) - 6}" class="rname">${esc(n)}</text>`;
  }).join("");
  const provs = m.provinces.map((p) => `<text x="${X(p.lon)}" y="${Y(p.lat)}" class="pname">${esc(p.name.replace("(涼州)", "·涼").replace("(揚州)", "·揚"))}</text>`).join("");
  const dots = m.regions.map((r) => `
    <g class="reg ${r.visited ? "vis" : ""} ${r.here ? "here" : ""}" data-id="${r.id}" transform="translate(${X(r.lon).toFixed(1)},${Y(r.lat).toFixed(1)})">
      ${r.here ? '<circle r="13" class="seal"/>' : ""}
      <circle r="${r.kind === "윤" ? 5.5 : 4}" class="dot"/>
      <text x="7" y="4" class="rlabel">${esc(r.name)}</text>
    </g>`).join("");
  openModal(`<h3>천하 지도</h3>
    <div class="map-wrap"><svg viewBox="0 0 1500 1400" class="map">
      <rect x="0" y="0" width="1500" height="1400" class="paper"/>
      <path d="${line(m.coast)}" class="coast"/>
      ${roads}${rivers}${riverNames}${provs}${dots}
      <text x="1450" y="70" class="compass">北</text>
    </svg></div>
    <div id="map-info" class="map-info">고을을 누르면 자세히 볼 수 있어요. 붉은 도장이 지금 있는 곳이에요.</div>`);
  document.querySelector(".modal-box").classList.add("wide");
  document.querySelectorAll(".reg").forEach((g) => {
    g.onclick = () => {
      const r = byId[g.dataset.id];
      const far = r.here ? "지금 이곳에 있다" : (r.days != null ? `걸어서 약 ${r.days}일` : "");
      const canGo = !r.here && STATE && STATE.phase === "world" && !STATE.dead;
      $("map-info").innerHTML = `<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap"><span><b>${esc(r.province)} ${esc(r.name)}</b> · 치소 ${esc(r.seat)} · ${far}</span>
        ${canGo ? `<button class="btn primary" id="map-go" style="padding:4px 14px">이곳으로 길을 떠난다</button>` : ""}</div>
        <span class="desc">${r.visited ? esc(r.desc) : "아직 가 본 적 없는 고을이다."}</span>`;
      const go = $("map-go");
      if (go) go.onclick = async () => {
        if (busy) return;
        busy = true; closeModal(); $("loading").classList.remove("hidden");
        try { render(await api("/api/travel", { dest: r.id })); } catch (e) { toast(e.message); }
        finally { busy = false; $("loading").classList.add("hidden"); }
      };
    };
  });
  const here = document.querySelector(".reg.here");
  if (here) here.scrollIntoView({ block: "center", inline: "center" });
}
/* ---------------- 집안과 재산 ---------------- */
async function openHouse() {
  const h = await api("/api/household");
  if (h.empty) { toast("아직 집안 살림을 볼 때가 아니에요."); return; }
  const fam = (h.family || []).map((f) => `<div class="hrow ${f.alive ? "" : "gone"}"><span class="k">${esc(f.rel)}</span>
      <b>${esc(f.name)}</b>${f.note ? ` <span class="desc">— ${esc(f.note)}</span>` : ""}</div>`).join("") || `<div class="desc">홀몸이다.</div>`;
  const land = (h.land || []).map((l) => `<div class="hrow"><span class="k">${esc(l.region)}</span>밭 <span class="gold">${l.mu}무</span>
      ${l.lease ? `<span class="desc">— ${l.lease}무는 소작 (${esc(l.tenant || "")})</span>` : ""}
      <div class="desc">${esc(l.quality)}${l.state ? " · " + esc(l.state) : ""}</div></div>`).join("");
  const gran = (h.granary || []).map((g) => `${esc(g.region)} 곳간 곡식 <span class="gold">${g.qty}곡</span>`).join(" · ");
  const goods = (h.goods || []).map((g) => `${esc(g.name)} ${g.qty}${esc(g.unit)}`).join(" · ");
  const prices = (h.prices || []).map((p) => `<div class="hrow price"><span>${esc(p.region)} <span class="desc">${esc(p.when)}</span></span>
      <span>${p.grain != null ? `곡식 한 곡 <span class="${p.grain >= 180 ? "red" : "gold"}">${p.grain}전</span>`
        : Object.entries(p.others || {}).slice(0, 2).map(([n, v]) => `${esc(n)} <span class="gold">${v}전</span>`).join(" · ") || `<span class="desc">값은 모름</span>`}</span></div>`).join("")
      || `<div class="desc">아직 장터에서 값을 알아본 적이 없다.</div>`;
  const body = (h.body || []).map((b) => `<div class="hrow">${esc(b)}</div>`).join("") || `<div class="desc">별 탈 없다.</div>`;
  const ledger = (h.ledger || []).map((l) => `<li><span class="d">${esc(l.date)}</span>${esc(l.text)}</li>`).join("");
  openModal(`<div class="house-head"><h3>家 · 집안과 재산</h3><span class="desc">${esc(h.date)} · ${esc(h.location)}</span></div>
    <div class="house">
      <div>
        <div class="hlabel">식구</div>${fam}
        ${h.wedding ? `<div class="hrow desc">${esc(h.wedding)}</div>` : ""}
        ${h.mourning ? `<div class="hrow desc">${esc(h.mourning)}</div>` : ""}
        <div class="hlabel">재산</div>
        <div class="hrow">돈 <span class="gold">${won(h.wealth)}전</span></div>
        ${land}
        ${gran ? `<div class="hrow">${gran}</div>` : ""}
        ${goods ? `<div class="hrow">짐: ${goods} <span class="desc">(짐 ${h.load} / ${h.capacity})</span></div>` : ""}
        ${(h.debts || []).map((d) => `<div class="hrow desc">${esc(d)}</div>`).join("")}
      </div>
      <div>
        <div class="hlabel">저잣거리 물가</div>${prices}
        <div class="hlabel">몸</div>${body}
      </div>
    </div>
    ${ledger ? `<div class="hlabel">집안 장부</div><ul class="chron">${ledger}</ul>` : ""}`);
  document.querySelector(".modal-box").classList.add("wide");
}
/* ---------------- 인물 수첩 ---------------- */
async function openPeople() {
  const d = await api("/api/people");
  if (d.empty || !(d.groups || []).length) { toast("아직 수첩에 적을 사람이 없어요."); return; }
  const groups = d.groups.map((g) => `<div class="hlabel">${esc(g.group)}</div>` + g.people.map((p) =>
    `<div class="hrow ${p.alive ? "" : "gone"}"><span class="k">${esc(p.label)}</span> <b>${esc(p.name)}</b>
      <div class="desc">${p.feeling ? esc(p.feeling) + " · " : ""}${esc(p.where)}</div>
      ${(p.notes || []).map((n) => `<div class="desc">— ${esc(n)}</div>`).join("")}</div>`).join("")).join("");
  openModal(`<div class="house-head"><h3>人 · 인물 수첩</h3><span class="desc">${esc(d.date)}</span></div>${groups}`);
  document.querySelector(".modal-box").classList.add("wide");
}
$("btn-people").onclick = openPeople;
$("btn-house").onclick = openHouse;
$("s-family").onclick = openHouse;
$("btn-load").onclick = () => openSaves(false);
$("btn-chronicle").onclick = openChronicle;
$("btn-settings").onclick = openSettings;
$("btn-title").onclick = () => { show("title"); init(); };

async function openSaves(canSave) {
  const saves = await api("/api/saves");
  const { characters, current } = await api("/api/characters");
  const chars = characters.map((c) => `
    <div class="slot${c.gid === current ? " current" : ""}">
      <div class="info"><b>${esc(c.name || "알 수 없는 인물")}</b>${c.age != null ? ` <span class="desc">${c.age}세${c.family ? " · " + esc(c.family) : ""}</span>` : ""}${c.gid === current ? ` <span class="tag">지금 하는 중</span>` : ""}<br>
        ${c.broken ? "<span class='desc'>파일이 망가졌어요</span>" : `${esc(c.date)} · ${esc(c.location)}<br><span class="desc">마지막으로 한 때 ${esc(c.saved_at)}${c.phase === "dead" ? " · 사망" : ""}</span>`}
      </div>
      ${!c.broken && c.gid !== current ? `<button class="btn" data-load="${c.slot}">이 인물로 하기</button>` : ""}
      <button class="btn ghost" data-del="${c.slot}" data-name="${esc(c.name || "이 인물")}">지우기</button>
    </div>`).join("") || "<p class='desc'>아직 인물이 없어요.</p>";
  const oldAuto = characters.length ? null : saves.find((s) => s.slot === "auto" && !s.empty);
  const slotRows = saves.filter((s) => s.slot !== "auto").map((s) => `
    <div class="slot">
      <div class="info"><b>칸 ${s.slot}</b><br>
        ${s.empty ? "<span class='desc'>비어 있음</span>" : `${esc(s.name)} · ${esc(s.date)} · ${esc(s.location)}<br><span class="desc">${esc(s.saved_at)}${s.phase === "dead" ? " · 사망" : ""}</span>`}
      </div>
      ${canSave ? `<button class="btn" data-save="${s.slot}">여기에 따로 저장</button>` : ""}
      ${!s.empty ? `<button class="btn" data-load="${s.slot}">불러오기</button>
        <button class="btn ghost" data-del="${s.slot}" data-name="칸 ${s.slot} (${esc(s.name)})">지우기</button>` : ""}
    </div>`).join("");
  const oldRow = oldAuto ? `
    <div class="slot"><div class="info"><b>예전 자동 저장</b><br>${esc(oldAuto.name)} · ${esc(oldAuto.date)} · ${esc(oldAuto.location)}<br><span class="desc">${esc(oldAuto.saved_at)}</span></div>
      <button class="btn" data-load="auto">불러오기</button></div>` : "";
  openModal(`<h3>내 인물들</h3>
    <p class="hint">인물마다 따로 자동 저장돼요. 고르면 그 인물이 마지막으로 멈춘 곳에서 이어져요. 필요 없는 인물은 '지우기'로 없애세요.</p>${chars}
    <h3 style="margin-top:18px">따로 저장한 칸</h3>
    <p class="hint">중요한 순간을 남겨 두고 싶을 때만 쓰세요. ${canSave ? "" : "(저장은 게임 안의 '저장' 단추에서)"}</p>${slotRows}${oldRow}`);
  document.querySelectorAll("[data-del]").forEach((b) => {
    b.onclick = async () => {
      if (!confirm(`'${b.dataset.name}' 저장을 완전히 지울까요?\n지우면 되돌릴 수 없어요.`)) return;
      try {
        await api("/api/delete_save", { slot: b.dataset.del }); toast("지웠어요.");
        const st = await api("/api/state");
        if (!st.phase || st.phase === "none") { closeModal(); show("title"); init(); } else { openSaves(canSave); }
      } catch (e) { toast(e.message); }
    };
  });
  document.querySelectorAll("[data-save]").forEach((b) => {
    b.onclick = async () => {
      const slot = b.dataset.save;
      const info = saves.find((x) => x.slot === slot);
      if (!info.empty && !confirm("이 슬롯에 덮어쓸까요?")) return;
      try { await api("/api/save", { slot }); toast("저장했어요."); openSaves(true); } catch (e) { toast(e.message); }
    };
  });
  document.querySelectorAll("[data-load]").forEach((b) => {
    b.onclick = async () => {
      try {
        const view = await api("/api/load", { slot: b.dataset.load });
        closeModal(); lastStoryLen = 0; show("game"); render(view); toast("불러왔어요.");
      } catch (e) { toast(e.message); }
    };
  });
}

async function openChronicle() {
  const list = await api("/api/chronicle");
  openModal(`<h3>연대기</h3><p class="hint">내가 겪었거나 알게 된 일만 적혀 있어요.</p>
    <ul class="chron">${list.map((c) => `<li><span class="d">${esc(c.date_text)}</span>${esc(c.text)}</li>`).join("") || "<li>아직 없음</li>"}</ul>`);
}

// 8단계: 사후 진실 공개 — 살아서는 몰랐던 것까지 모두 드러난다
async function openAfterlife() {
  const a = await api("/api/afterlife");
  if (a.locked) { toast("살아 있는 동안에는 볼 수 없어요."); return; }
  const truthBlock = (t) => `
    <div class="truth"><div class="pub">세상에 알려진 사인: ${esc(t.public)}</div>
      ${t.truth.map((x) => `<div class="real${t.plot ? " plot" : ""}">${esc(x)}</div>`).join("")}
      ${t.chain && t.chain.length > 1 ? `<details><summary>사건의 경과</summary><ul class="chron">${t.chain.map((c) => `<li><span class="d">${esc(c.date)}</span>${esc(c.text)}</li>`).join("")}</ul></details>` : ""}
    </div>`;
  const sec = (title, body) => (body ? `<div class="hlabel">${title}</div>${body}` : "");
  const list = (arr, f) => (arr && arr.length ? arr.map(f).join("") : "");
  openModal(`<h3>${esc(a.name)} 열전</h3>
    <div class="biog">${a.bio.map((p) => `<p>${esc(p)}</p>`).join("")}</div>
    ${sec("당신의 죽음", truthBlock(a.death))}
    ${sec("남긴 것", list(a.legacy, (x) => `<p>${esc(x)}</p>`))}
    ${sec("살아서는 몰랐던 속마음", list(a.feelings, (x) => `<p>${esc(x)}</p>`))}
    ${sec("당신이 끝내 몰랐던 일", a.unknown.length ? `<ul class="chron">${list(a.unknown, (x) => `<li><span class="d">${esc(x.date)}</span>${esc(x.text)}</li>`)}</ul>` : "")}
    ${sec("당신의 손이 닿은 죽음과 모략", list(a.deeds, (x) => `<div class="who"><b>${esc(x.name)}</b> <span class="desc">${esc(x.date)}</span>${truthBlock(x)}</div>`))}
    ${sec("가까운 이들의 죽음", list(a.close, (x) => `<div class="who"><b>${esc(x.name)}</b> <span class="desc">${x.rel ? esc(x.rel) + " · " : ""}${esc(x.date)}${x.age ? ` · ${x.age}세` : ""}</span>${truthBlock(x)}</div>`))}
    ${sec("같은 시대를 산 사람들", list(a.figures, (f) => `<div class="who"><b>${esc(f.name)}</b> <span class="desc">${f.born}년생${f.met ? " · 만난 적 있음" : ""}</span><p>${esc(f.end)}</p>${f.truth.map((x) => `<p class="real plot">${esc(x)}</p>`).join("")}</div>`))}
    ${sec("살았던 동안의 천하", a.world.length ? `<details><summary>${a.world.length}가지 큰일</summary><ul class="chron">${list(a.world, (x) => `<li><span class="d">${esc(x.date)}</span>${esc(x.text)}</li>`)}</ul></details>` : "")}`);
  document.querySelector(".modal-box").classList.add("wide");
}

async function openSettings() {
  const s = await api("/api/settings");
  const jv = await api("/api/java").catch(() => ({ topics: [], jdk: false }));
  openModal(`<h3>설정</h3>
    <div class="form-row">Claude API 키 ${s.has_key ? `(현재: ${esc(s.key_hint)})` : "(아직 없음)"}
      <input id="set-key" type="password" placeholder="${s.has_key ? "바꿀 때만 입력" : "sk-ant-로 시작하는 키"}" autocomplete="off"></div>
    <div class="form-row">AI 모델 <select id="set-model">${s.models.map((m) => `<option value="${m.id}" ${m.id === s.model ? "selected" : ""}>${esc(m.label)}</option>`).join("")}</select></div>
    <label class="check form-row" style="flex-direction:row;gap:8px;align-items:center"><input type="checkbox" id="set-mix" ${s.mix_cheap ? "checked" : ""}>
      섞어 쓰기 — 중요한 장면(역사 인물, 전투, 혼례·장례, 역사 사건)만 위 모델로, 나머지는 저렴한 Haiku로 (추천)</label>
    <div class="form-row">하루 AI 사용 한도 (원) <input id="set-limit" type="number" min="0" step="1000" value="${s.daily_limit_krw}"></div>
    <div class="form-row">환율 (1달러 = 몇 원, 요금 계산용) <input id="set-rate" type="number" min="1" value="${s.krw_per_usd}"></div>
    <div class="form-row">AI 생각 깊이 <select id="set-effort">
      ${["low", "medium", "high"].map((e) => `<option value="${e}" ${e === s.effort ? "selected" : ""}>${{ low: "낮음 (빠르고 저렴, 추천)", medium: "보통", high: "높음 (느리고 비쌈)" }[e]}</option>`).join("")}
    </select></div>
    <div class="hlabel">Java 학습</div>
    <label class="check form-row" style="flex-direction:row;gap:8px;align-items:center"><input type="checkbox" id="set-java" ${s.java_on ? "checked" : ""}>
      성공 가능성이 희박한 선택지를 고르면 Java 문제가 나온다</label>
    <div class="form-row">출제 빈도 <select id="set-jfreq">${[["always", "희박한 선택마다 늘"], ["often", "자주"], ["sometimes", "가끔"]].map(([k, l]) => `<option value="${k}" ${k === s.java_freq ? "selected" : ""}>${l}</option>`).join("")}</select></div>
    <div class="form-row">학습 범위 (배운 데까지 고르세요)
      <div class="jtopics" id="set-jtopics">${(jv.topics || []).map((t) => `<label><input type="checkbox" value="${t.key}" ${s.java_topics.includes(t.key) ? "checked" : ""}> ${esc(t.label)}${t.n ? ` <span class="desc">${t.n}문제 · ${t.rate}%</span>` : ""}</label>`).join("")}</div></div>
    <p class="hint">${jv.jdk ? "JDK가 있어서 코드 작성 문제는 실제로 컴파일해 채점해요." : "이 컴퓨터에 JDK가 없어서 코드 작성 문제는 빼고 내요 (출력 예측·빈칸·오류 찾기). JDK를 설치하면 코드 작성 문제도 나와요."}</p>
    <p class="hint">API 키는 이 컴퓨터의 config 폴더에만 저장돼요. 요금은 대략적인 추정이에요.</p>
    ${s.has_key ? `<button class="btn" id="set-clear">키 지우기</button>` : ""}
    <div style="display:flex;justify-content:flex-end;gap:10px"><button class="btn primary" id="set-save">저장</button></div>`);
  $("set-save").onclick = async () => {
    const body = {
      model: $("set-model").value, daily_limit_krw: parseInt($("set-limit").value || "0", 10),
      krw_per_usd: parseInt($("set-rate").value || "1400", 10), effort: $("set-effort").value, mix_cheap: $("set-mix").checked,
      java_on: $("set-java").checked, java_freq: $("set-jfreq").value,
      java_topics: Array.from(document.querySelectorAll("#set-jtopics input:checked")).map((x) => x.value),
    };
    const key = $("set-key").value.trim();
    if (key) body.api_key = key;
    try { await api("/api/settings", body); closeModal(); toast("설정을 저장했어요."); refreshUsage(); } catch (e) { toast(e.message); }
  };
  if ($("set-clear")) $("set-clear").onclick = async () => {
    if (!confirm("저장된 API 키를 지울까요?")) return;
    await api("/api/settings", { api_key: "" }); closeModal(); toast("키를 지웠어요.");
  };
}

async function refreshUsage() {
  try { const st = await api("/api/state"); renderUsage(st.usage); } catch (e) { /* 무시 */ }
}

init().catch((e) => toast(e.message));
