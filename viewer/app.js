"use strict";

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const dims = {attribute:"属性", action:"动作", layout:"布局", scene:"场景", relation:"关系"};
const marks = {picture:50, lpips:25, psnr:25};
const names = {picture:"画面", lpips:"LPIPS", psnr:"PSNR"};
const statusText = {failed:"请求失败", no_svg:"未提取到 SVG", truncated:"输出截断", parse_error:"解析失败",
  violation:"未通过合规检查", render_error:"渲染失败"};
const pageSize = 8;
const gallery = $("gallery"), board = $("board"), picker = $("picker"), lb = $("lb");
let data, known = new Set(), selected = new Set(), panels = [], visible = [], shown = pageSize;
let mode = params.get("view") === "scores" ? "scores" : "gallery";
let compact = params.get("size") === "compact";
let isLoading = false, toastTimer;
const cursor = {item:0, model:0};

const icon = n => '<svg aria-hidden="true"><use href="#i-' + n + '"/></svg>';
const html = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const fmt = n => Number.isFinite(n) ? n.toFixed(2) : "—";
const runs = () => data.models.filter(m => m.kind === "run");
const officialModel = m => m.kind === "baseline";
const scoreOnly = m => officialModel(m) && !m.count;
const groupModels = group => data.models.filter(m => m.kind === group);
const dot = color => '<i class="dot" style="--dot:' + color + '"></i>';
const isFull = m => m.score && !m.score.incomplete && m.score.items === data.total;
const displayMetrics = Object.keys(marks);
const getModels = () => data.models.filter(m => selected.has(m.key));
function notify(message) {
  clearTimeout(toastTimer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => $("toast").hidden = true, 2400);
}

function defaults() {
  // Keep the starting view legible even when there are dozens of older runs.
  return new Set(runs().slice(0,3).map(m => m.key));
}

function initSelection() {
  if (!params.has("m")) {
    selected = defaults();
    return;
  }
  const saved = params.get("m").split(",");
  const keys = new Set(data.models.map(m => m.key));
  selected = new Set(saved.filter(k => keys.has(k)));
  if (!selected.size && saved.some(Boolean)) selected = defaults();
}

function saveUrl(all = false) {
  const u = new URL(location.href);
  u.search = "";
  u.hash = "";
  function set(k, val, fallback = "") {
    if (val === fallback) u.searchParams.delete(k);
    else u.searchParams.set(k, val);
  }
  for (const f of ["cat","src","cov","q","sort"]) {
    set(f, $("f-" + f).value, f === "sort" ? "cover" : "");
  }
  set("view", mode, "gallery");
  set("size", compact ? "compact" : "");
  set("scores", $("show-scores").checked ? "1" : "");
  if (all || params.has("m") || !sameSelection()) u.searchParams.set("m", [...selected].join(","));
  else u.searchParams.delete("m");
  history.replaceState(null, "", u);
  return u.href;
}

function sameSelection() {
  const preset = defaults();
  return preset.size === selected.size && [...preset].every(k => selected.has(k));
}

async function share() {
  const url = saveUrl(true);
  try {
    await navigator.clipboard.writeText(url);
    notify("链接已复制");
  } catch {
    const field = document.createElement("textarea");
    field.value = url;
    field.style = "position:fixed;left:-100vw";
    document.body.append(field);
    field.select();
    const copied = document.execCommand("copy");
    field.remove();
    if (copied) notify("链接已复制");
    else window.prompt("复制链接", url);
  }
}

function header() {
  const counts = [
    [data.total, "道题"], [new Set(data.cases.map(c => c.cat)).size, "个类别"],
    [runs().length, "组实验"]
  ];
  $("facts").innerHTML = counts.map(([n,label]) => '<span><b>' + n + '</b>' + label + '</span>').join("");
  $("demo-label").hidden = !data.demo;
  $("formula").innerHTML = data.demo ? "仅展示合成样例与 PSNR，不计算综合分" : displayMetrics.map(k =>
    '<span>' + dot('var(--' + k + ')') + names[k] + ' ' + marks[k] + ' 分</span>').join("");
  $("clock").textContent = data.generated.slice(-8) + " 更新";
  $("clock").title = data.generated + " · 每分钟自动更新";
  $("clock").classList.add("ready");
}

function initFilters() {
  const titles = {cat:"全部类别", src:"全部来源"};
  for (const field of Object.keys(titles)) {
    const el = $("f-" + field);
    const vals = data.cases.map(c => c[field]).filter(Boolean);
    const options = [...new Set(vals)].sort((a,b) => a.localeCompare(b,"zh"));
    el.replaceChildren(new Option(titles[field], ""));
    for (const opt of options) el.add(new Option(opt + " (" + vals.filter(v => v === opt).length + ")",opt));
  }
  for (const field of ["cat", "src", "cov", "sort"]) {
    const el = $("f-" + field);
    const val = params.get(field) ?? (field === "sort" ? "cover" : "");
    if ([...el.options].some(o => o.value === val)) el.value = val;
  }
  $("f-q").value = params.get("q") || location.hash.match(/^#c-(.+)$/)?.[1] || "";
  $("f-q").placeholder = "搜索题号，如 " + (data.cases[0]?.id || "");
  $("show-scores").checked = params.get("scores") === "1";
  $("score-label").textContent = data.demo ? "显示 PSNR" : "显示分数";
}

function buildPicker() {
  const groups = {run:"本地实验", baseline:"基线模型"};
  const render = m => `
    <label class="model">
      <input type="checkbox" value="${html(m.key)}" ${selected.has(m.key) ? "checked" : ""}>
      ${dot(m.color)}<span>${html(m.label)}</span>
      <small>${officialModel(m) ? (m.count ? m.count + " 张预览" : "仅成绩") : m.count + " / " + data.total}</small>
    </label>`;
  $("pop").innerHTML = Object.entries(groups).map(([kind,title]) => {
    const list = data.models.filter(m => m.kind === kind);
    if (kind !== "run" && !list.length) return "";
    return `<div class="group"><div class="group-title">${title}<span>${kind !== "run" ? "可用内容" : "已渲染"}</span></div>
      ${list.length ? list.map(render).join("") : '<p>等待本地实验写入结果</p>'}</div>`;
  }).join("");
  $("done").textContent = "完成 (" + selected.size + ")";
}

function updateSelection() {
  buildPicker();
  if (mode === "gallery") drawGallery();
  saveUrl();
}

function selection() {
  const models = getModels();
  $("presets").hidden = !data.models.some(officialModel);
  for (const b of $("presets").querySelectorAll("button")) {
    const group = groupModels(b.dataset.group);
    b.disabled = group.length === 0;
    b.setAttribute("aria-pressed", String(group.length === models.length && group.every(m => selected.has(m.key))));
  }
  $("source-note").textContent = models.some(scoreOnly)
    ? "仅有成绩的模型不参与图片覆盖筛选。" : "点击「对比模型」可同时选择本地实验与基线。";
  $("f-cov").disabled = !models.some(m => !scoreOnly(m));
  if ($("f-cov").disabled) $("f-cov").value = "";
  $("pcount").textContent = models.length;
  $("chips").innerHTML = models.map(m => `
    <button class="chip" data-key="${html(m.key)}" title="${html(m.label)} · 点击移除">
      ${dot(m.color)}<span>${html(m.label)}</span>
      <small>${scoreOnly(m) ? "仅成绩" : (officialModel(m) ? "预览 " : "") + m.count + "/" + data.total}</small>${icon("close")}
    </button>`).join("") || '<span class="muted">仅显示原图，可在「对比模型」中添加结果</span>';
}

function imgPath(it, m, mode = "thumb") {
  const route = m.kind === "orig" ? "orig" : m.kind + "/" + encodeURIComponent(m.dir);
  return mode + "/" + route + "/" + encodeURIComponent(it.id);
}
function has(it, m) { return m.kind === "orig" ? it.original : m.idSet.has(it.id); }
function missing(it,m) {
  if (m.kind === "orig") return "缺少原图";
  if (officialModel(m)) return Number.isFinite(m.scores?.[it.id]) ? "未附生成图" : "暂无逐题成绩";
  return statusText[m.errors?.[it.id]] || (m.score ? "暂无渲染图" : "等待渲染");
}
function filtered(models) {
  models = models.filter(m => !scoreOnly(m));
  const cat = $("f-cat").value, src = $("f-src").value;
  const q = $("f-q").value.trim().toLowerCase(), cov = $("f-cov").value, sort = $("f-sort").value;
  const list = [];
  for (const c of data.cases) {
    if (cat && c.cat !== cat || src && c.src !== src || q && !c.id.toLowerCase().includes(q)) continue;
    const count = models.filter(m => has(c,m)).length;
    if (cov === "full" && (!models.length || count !== models.length) || cov === "any" && !count || cov === "miss" && count === models.length) continue;
    list.push({...c, count});
  }
  const cmp = {
    cat:(a,b) => a.cat.localeCompare(b.cat, "zh"),
    cover:(a,b) => b.count - a.count,
    order:() => 0,
  }[sort];
  return list.sort((a,b) => cmp(a,b) || a.order - b.order);
}

function scorePanel(it, m) {
  const parts = m.parts[it.id];
  if (!$("show-scores").checked) {
    return `<div class="miss">${icon("board")}未附生成图<button class="link reveal">查看逐题成绩</button></div>`;
  }
  const bars = displayMetrics.map(k => `<div class="part">
    <span>${names[k]}</span>
    <i><b style="width:${100 * parts[k] / marks[k]}%;background:var(--${k})"></b></i>
    <span>${fmt(parts[k])} <small>/ ${marks[k]}</small></span>
  </div>`).join("");
  return `<div class="miss breakdown">
    <div class="point"><strong>${fmt(m.scores[it.id])}</strong> / 100</div>
    ${bars}<small>基线成绩 · 未附生成图</small>
  </div>`;
}

function scoreLabel(it, m) {
  if (!$("show-scores").checked) return "";
  const score = m.scores?.[it.id];
  if (Number.isFinite(score)) return fmt(score) + " 分";
  const db = m.psnr_db?.[it.id];
  return Number.isFinite(db) || db === "∞" ? "PSNR " + (db === "∞" ? db : fmt(db)) + " dB" : "";
}

function panel(it, m, i) {
  const orig = m.kind === "orig";
  const label = html(m.label);
  const asScore = !has(it,m) && m.parts?.[it.id];
  const score = scoreLabel(it,m);
  const badge = !asScore && score ? '<strong class="score">' + score + '</strong>' : "";
  const image = has(it,m) ? `
    <button class="pic" aria-label="放大 ${label}" data-model="${i}">
      <img loading="lazy" decoding="async" src="${imgPath(it,m)}" alt="${it.id} · ${label}">
      <span class="expand">${icon("expand")}</span>
    </button>` : asScore ? scorePanel(it,m) : `<div class="miss">${icon("gallery")}${missing(it,m)}</div>`;
  return `<figure class="${orig ? 'orig' : ''}">${image}<figcaption>
    ${orig ? icon("gallery") : dot(m.color)}<span title="${label}">${label}</span>
    ${orig ? '<small>' + it.width + ' × ' + it.height + '</small>' : badge}
  </figcaption></figure>`;
}

function card(it,i) {
  const n = panels.filter(m => m.kind !== "orig" && !scoreOnly(m)).length;
  return `<article id="c-${it.id}" data-index="${i}">
    <div class="case-head">
      <h2>${it.id}</h2>
      <span class="badge">${html(it.cat)}</span><span class="badge">${html(it.src)}</span>
      ${n ? '<small class="coverage ' + (it.count === n ? "full" : "") + '">有图 ' + it.count + '/' + n + '</small>' : ""}
    </div>
    <div class="panels">${panels.map((m,mi) => panel(it,m,mi)).join("")}</div>
  </article>`;
}

function drawGallery() {
  if (!data) return;
  selection();
  const models = getModels();
  panels = [{kind:"orig",label:"原图"},...models];
  visible = filtered(models);
  updateCards();
  $("loose").setAttribute("aria-pressed", String(!compact));
  $("dense").setAttribute("aria-pressed", String(compact));
}

function updateCards() {
  const list = $("list");
  list.classList.toggle("compact",compact);
  list.classList.toggle("solo",panels.length === 1);
  const cols = !compact && [6,9].includes(panels.length) ? 3 : Math.min(compact ? 7 : 4,panels.length);
  list.style.setProperty("--cols", cols);
  const slice = visible.slice(0,shown);
  // Keep loaded images and the reading position when refreshing progress.
  const markup = slice.map(card).join("");
  if (list.rendered !== markup) {
    list.innerHTML = markup;
    list.rendered = markup;
  }
  $("count").textContent = "已显示 " + slice.length + " / " + visible.length + " 题";
  $("empty").hidden = visible.length !== 0;
  $("more").hidden = slice.length >= visible.length;
}

function refreshFilter() {
  shown = pageSize;
  drawGallery();
  saveUrl();
}
function clearFilters() {
  for (const f of ["cat","src","cov","q"]) $("f-" + f).value = "";
  $("f-sort").value = "cover";
  refreshFilter();
}

function progressCard(m) {
  const status = data.demo ? "合成演示" : m.written === data.total ? "已作答" : "未出分";
  const line = (title,n,total,cls) => `<div class="progress-row"><span>${title}</span>
    <progress class="${cls}" value="${n}" max="${total || 1}"></progress>
    <span>${n} <small>/ ${total}</small></span></div>`;
  return `<article class="progress-card">
    <div class="progress-title">${dot(m.color)}<h3>${html(m.label)}</h3><span class="badge">${status}</span></div>
    ${line("已作答",m.written,data.total,"")}
    ${line("已渲染",m.count,data.total,"render")}
    ${Object.keys(m.psnr_db).length ? line("已算 PSNR",Object.keys(m.psnr_db).length,m.count,"judged") : ""}
  </article>`;
}

function table(rows, local) {
  const head = displayMetrics.map(k => '<th>' + names[k] + ' <small>/' + marks[k] + '</small></th>').join("");
  const dimsHead = Object.values(dims).map(d => "<th>" + d + "</th>").join("");
  const cols = rows.map(r => {
    const s = r.score;
    const complete = !local || isFull(r);
    const state = !s ? "未出分" : complete ? "已完成" : s.incomplete ? "未评完" : "子集";
    const meta = local ? `<div class="tags"><span class="${complete ? "ok" : "pending"}">${state}</span></div>`
      : `<div class="tags">${r.count ? r.count + " 张预览" : "仅成绩"}</div>`;
    const points = displayMetrics.map(k => '<td>' + fmt(s?.[k]) + '</td>').join("");
    const dimCells = Object.keys(dims).map(k => {
      const pct = s?.dims[k];
      return Number.isFinite(pct) ? '<td><span class="dim" style="--val:' + pct + '%">' + pct.toFixed(1) + '</span></td>' : '<td>—</td>';
    }).join("");
    const total = s ? `<strong class="total ${complete ? "ok" : "pending"}">${fmt(s.total)}</strong>
      <div class="stack">${displayMetrics.map(k => '<i style="width:' + s[k] + '%;background:var(--' + k + ')"></i>').join("")}</div>` : "—";
    const name = r.key ? '<button class="link pick-one" data-key="' + html(r.key) + '">' + html(r.label) + '</button>' : html(r.label);
    return `<tr><th scope="row">${name}${meta}</th>
      ${local ? '<td>' + r.count + ' <small>/ ' + data.total + '</small></td>' : ""}
      <td>${total}</td>${points}
      ${local ? '<td>' + (s ? s.items - s.incomplete : "—") + ' <small>/ ' + data.total + '</small></td>' : ""}
      <td>${s?.gate ?? "—"}</td><td>${s?.incomplete ?? "—"}</td>${dimCells}</tr>`;
  }).join("");
  return `<div class="table-wrap" tabindex="0"><table>
    <thead><tr><th scope="col">${local ? '实验名称' : '模型'}</th>${local ? "<th>已渲染</th>" : ""}
    <th>综合分 <small>/100</small></th>${head}${local ? "<th>已计分</th>" : ""}
    <th>门槛失败</th><th>未评完</th>${dimsHead}</tr></thead>
    <tbody>${cols}</tbody></table></div>`;
}

function drawBoard() {
  if (!data) return;
  const all = runs();
  const live = all.filter(m => !m.score);
  const group = m => isFull(m) ? 0 : m.score ? 1 : 2;
  const sorted = all.sort((a,b) => group(a) - group(b) || (b.score?.total || 0) - (a.score?.total || 0));
  const official = data.models.filter(officialModel);
  const head = (s,n) => '<h2>' + s + '<span>' + n + '</span></h2>';
  const h = `
    ${live.length ? head("作答进度",live.length) + '<div class="live">' + live.map(progressCard).join("") + '</div>' : ""}
    ${data.demo ? '<p>演示使用合成图片和模拟作答。请在「逐题对比」中打开「显示 PSNR」，查看每张图的像素指标。演示不生成综合成绩。</p>' :
      head("本地实验",all.length) + '<p>点击实验名查看逐题对比。画面维度为百分制，三项分值按各自满分展示。</p>' +
      (all.length ? table(sorted,true) : '<article class="muted">尚无本地实验。完成作答后，结果会自动出现在此处。</article>')}
    ${official.length ? head("基线成绩",official.length) +
       '<p>点击模型名查看逐题成绩。请使用相同题集和计分规则进行比较。</p>' +
       table(official,false) : ""}`;
  if (board.rendered !== h) {
    const offsets = [...board.querySelectorAll(".table-wrap")].map(el => el.scrollLeft);
    board.innerHTML = h;
    board.rendered = h;
    board.querySelectorAll(".table-wrap").forEach((el,i) => el.scrollLeft = offsets[i] || 0);
  }
}

function drawMode() {
  const isGallery = mode === "gallery";
  $("gallery-tab").setAttribute("aria-pressed",String(isGallery));
  $("board-tab").setAttribute("aria-pressed",String(!isGallery));
  $("setup").hidden = !data || data.total > 0;
  $("display").hidden = !isGallery || !data?.total;
  gallery.hidden = !isGallery || !data?.total;
  board.hidden = isGallery || !data?.total;
  if (!data?.total) return;
  if (isGallery) drawGallery(); else drawBoard();
}

function showMode(next) { mode = next; drawMode(); saveUrl(); }

function renderLightbox() {
  const it = visible[cursor.item], m = panels[cursor.model];
  if (!it || !m) return lb.close();
  $("lb-id").textContent = it.id;
  const grade = scoreLabel(it,m);
  $("lb-tags").textContent = m.label + (grade ? " · " + grade : "");
  $("lb-pos").textContent = (cursor.item + 1) + " / " + visible.length;
  const img = $("lb-img"), msg = $("lb-miss");
  const ok = has(it,m);
  img.hidden = !ok;
  msg.hidden = ok;
  img.alt = it.id + " · " + m.label;
  if (ok) img.src = imgPath(it,m,"img");
  else msg.textContent = missing(it,m);
  img.onerror = () => { img.hidden = true; msg.hidden = false; msg.textContent = "图片加载失败"; };
  $("lb-prev").disabled = cursor.item <= 0;
  $("lb-next").disabled = cursor.item >= visible.length - 1;
  $("lb-strip").innerHTML = panels.map((p,i) =>
    `<button aria-pressed="${cursor.model === i}" data-model="${i}" title="${html(p.label)}">
    ${has(it,p) ? '<img src="' + imgPath(it,p) + '" alt="">' : '<span class="placeholder">' + missing(it,p) + '</span>'}
    <span>${html(p.label)}</span></button>`).join("");
  $("lb-strip").children[cursor.model].scrollIntoView({block:"nearest", inline:"nearest"});
}
function step(item, model) {
  if (cursor.item + item < 0 || cursor.item + item >= visible.length ||
      cursor.model + model < 0 || cursor.model + model >= panels.length) return;
  cursor.item += item;
  cursor.model += model;
  renderLightbox();
}

async function refresh(force = false) {
  if (isLoading || lb.open || picker.open) return;
  isLoading = true;
  $("refresh").disabled = true;
  try {
    const r = await fetch("api/meta" + (force ? "?force=1" : ""), {cache:"no-store"});
    if (!r.ok) throw new Error("HTTP " + r.status);
    const next = await r.json();
    if (lb.open || picker.open) return;
    const first = !data?.total;
    data = next;
    for (const m of data.models) m.idSet = new Set(m.have);
    const current = new Set(data.models.map(m => m.key));
    if (first) {
      initSelection();
      initFilters();
    } else {
      if (params.has("m")) {
        for (const k of params.get("m").split(",")) if (!known.has(k) && current.has(k)) selected.add(k);
      } else if (selected.size || !known.size) {
        for (const m of runs()) if (!known.has(m.key)) selected.add(m.key);
      }
      selected = new Set([...selected].filter(k => current.has(k)));
    }
    known = current;
    header();
    drawMode();
    $("error").hidden = true;
    if (force) notify("数据已刷新");
  } catch (e) {
    console.error(e);
    $("error").hidden = false;
    $("clock").textContent = "刷新失败";
    $("clock").classList.remove("ready");
  } finally {
    isLoading = false;
    $("refresh").disabled = false;
  }
}

function boot() {
  $("refresh").onclick = () => refresh(true);
  $("share").onclick = share;
  $("back").onclick = () => window.scrollTo({top:0,behavior:"smooth"});
  $("gallery-tab").onclick = () => showMode("gallery");
  $("board-tab").onclick = () => showMode("scores");
  $("pbtn").onclick = () => { buildPicker(); picker.showModal(); };
  $("presets").onclick = e => {
    const b = e.target.closest("button[data-group]");
    if (!b) return;
    selected = new Set(groupModels(b.dataset.group).map(m => m.key));
    if (b.dataset.group !== "run") $("show-scores").checked = true;
    shown = pageSize;
    updateSelection();
  };
  $("done").onclick = $("pick-close").onclick = () => picker.close();
  picker.onclick = e => {
    if (e.target !== picker) return;
    const rect = picker.getBoundingClientRect();
    if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom) picker.close();
  };
  $("pop").onchange = e => {
    const el = e.target;
    if (el.checked && data.models.some(m => m.key === el.value && officialModel(m))) $("show-scores").checked = true;
    if (el.checked) selected.add(el.value); else selected.delete(el.value);
    $("done").textContent = "完成 (" + selected.size + ")";
    drawGallery(); saveUrl();
  };
  $("pop-all").onclick = () => {
    selected = new Set(data.models.map(m => m.key));
    if (data.models.some(officialModel)) $("show-scores").checked = true;
    updateSelection();
  };
  $("pop-none").onclick = () => { selected.clear(); updateSelection(); };
  $("pop-reset").onclick = () => { selected = defaults(); updateSelection(); };
  $("chips").onclick = e => {
    const btn = e.target.closest("button[data-key]");
    if (btn) { selected.delete(btn.dataset.key); updateSelection(); }
  };
  $("board").onclick = e => {
    const btn = e.target.closest("button[data-key]");
    if (!btn) return;
    selected = new Set([btn.dataset.key]);
    if (getModels().some(officialModel)) $("show-scores").checked = true;
    clearFilters();
    showMode("gallery"); window.scrollTo(0,0);
  };
  for (const f of ["cat","src","cov","sort"]) $("f-" + f).onchange = refreshFilter;
  $("f-q").oninput = refreshFilter;
  $("reset").onclick = $("clear").onclick = clearFilters;
  $("show-scores").onchange = () => { if (data) updateCards(); saveUrl(); };
  $("more").onclick = () => { shown += pageSize; updateCards(); };
  $("loose").onclick = $("dense").onclick = e => {
    compact = e.currentTarget.id === "dense"; drawGallery(); saveUrl();
  };
  $("list").onclick = e => {
    if (e.target.closest(".reveal")) {
      $("show-scores").checked = true;
      updateCards(); saveUrl(); return;
    }
    const b = e.target.closest(".pic");
    if (!b) return;
    cursor.item = Number(b.closest("article").dataset.index);
    cursor.model = Number(b.dataset.model);
    lb.showModal();
    renderLightbox();
    $("lb-close").focus({preventScroll: true});
  };
  $("list").addEventListener("error", e => {
    const b = e.target.closest(".pic");
    if (b) { b.classList.add("miss"); b.textContent = "图片加载失败，点击重试"; }
  },true);
  $("lb-close").onclick = () => lb.close();
  $("lb-prev").onclick = () => step(-1,0);
  $("lb-next").onclick = () => step(1,0);
  $("lb-stage").onclick = e => { if (e.target === $("lb-stage")) lb.close(); };
  $("lb-strip").onclick = e => {
    const b = e.target.closest("button[data-model]");
    if (b) { cursor.model = Number(b.dataset.model); renderLightbox(); }
  };
  document.addEventListener("keydown", e => {
    if (!lb.open || e.altKey || e.ctrlKey || e.metaKey) return;
    const dir = {ArrowLeft:[0,-1], ArrowRight:[0,1], PageUp:[-1,0], PageDown:[1,0]}[e.key];
    if (dir) { e.preventDefault(); step(...dir); }
  });
  drawMode();
  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 60000);
}

boot();
