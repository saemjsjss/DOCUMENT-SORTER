"use strict";
// Calls Python: pywebview's js_api in the app window, or the dev bridge in a browser.
async function call(method, ...args) {
  if (window.pywebview && window.pywebview.api) return window.pywebview.api[method](...args);
  const r = await fetch("/api/" + method, { method: "POST", body: JSON.stringify(args) });
  return r.json();
}

// The app window injects window.pywebview.api a moment after the page loads; the dev bridge
// answers POST /api/... at once. Wait for whichever is there.
function bridgeReady() {
  if (window.pywebview && window.pywebview.api) return Promise.resolve();
  const app = new Promise((r) => window.addEventListener("pywebviewready", r, { once: true }));
  const dev = fetch("/api/categories", { method: "POST", body: "[]" })
    .then((r) => (r.ok ? undefined : new Promise(() => {})), () => new Promise(() => {}));
  return Promise.race([app, dev]);
}

const $ = (id) => document.getElementById(id);
let cats = [], st = null, sel = 0, nameTouched = false, polling = null;
const label = (n) => (cats.find((c) => c.n === n) || {}).label || "";

function keyFor(n) { return n <= 9 ? String(n) : n === 10 ? "0" : "⇧" + (n - 10 === 10 ? "0" : n - 10); }

function renderPicker() {
  const cur = st && st.pages[sel] ? st.pages[sel].category : null;
  $("picker").innerHTML = cats.map((c) =>
    `<button data-n="${c.n}" class="${c.n === cur ? "on" : ""}"><kbd>${keyFor(c.n)}</kbd>${c.n} ${c.label}</button>`).join("");
}

function pageLabel(p) {
  if (p.category) return `<span class="label">${p.category} ${label(p.category)}</span>`;
  return `<span class="label check">CHECK – ${p.check || "reading"}</span>`;
}

function render() {
  if (!st) return;
  $("cancel").hidden = st.finished;
  $("progress").textContent = st.finished ? `${st.total} pages` : `Reading page ${st.done} of ${st.total}…`;
  $("testline").textContent = st.test_line || "";
  $("warnings").innerHTML = (st.error ? [st.error] : []).concat(st.warnings).map((w) => `<div>${w}</div>`).join("");
  $("thumbs").innerHTML = st.pages.map((p, i) =>
    `<div class="thumb ${i === sel ? "sel" : ""} ${p.group !== null ? "in-group" : ""}" data-i="${i}">
       <span class="n">${i + 1}</span><img src="${p.thumb}" alt="Page ${i + 1}">${pageLabel(p)}</div>`).join("");
  const byCat = {};
  st.pages.forEach((p, i) => { if (p.category) (byCat[p.category] = byCat[p.category] || []).push(p); });
  $("files").innerHTML = st.files.map(([n, count]) => {
    const pages = byCat[n].slice().sort((a, b) => a.order - b.order);
    return `<li><div class="fname">${n} ${label(n).toUpperCase()} <small>(${count} p)</small></div>
      <div class="fpages" data-n="${n}">${pages.map((p, pos) =>
        `<span draggable="true" data-i="${p.index}" data-pos="${pos}">p${p.index + 1}</span>`).join("")}</div></li>`;
  }).join("");
  if (!nameTouched && st.student_name) $("name").value = st.student_name;
  $("blockers").innerHTML = st.blockers.map((b) => `<li>${b}</li>`).join("");
  const savedClean = st.saved_to && !st.unsaved;  // saved, and nothing changed since
  $("save").disabled = !st.finished || st.blockers.length > 0 || savedClean;
  $("save").textContent = st.saved_to ? "Save changes (replaces the saved copy)" : "Save";
  $("save").hidden = st.failed;
  $("failed").hidden = !st.failed;
  $("saved").hidden = !st.saved_to;
  if (st.saved_to) $("open-saved").onclick = () => call("open_folder", st.saved_to);
  if (st.saved_to) $("saved-path").textContent = st.saved_to + (st.unsaved ? " – changed since, not saved yet" : "");
  renderPicker();
}

async function select(i) {
  if (!st || i < 0 || i >= st.pages.length) return;
  sel = i;
  render();
  const el = document.querySelector(`.thumb[data-i="${i}"]`);
  if (el) el.scrollIntoView({ block: "nearest" });
  if (st.finished || i < st.done) {
    const img = await call("page_image", i);
    if (sel === i) $("big").src = img;  // a later click may have moved on while this page was drawn
  }
}

async function rotate() {
  if (!st || !st.finished) return;
  st = await call("rotate", sel);
  st.blockers = (await call("state", $("name").value)).blockers;
  render();
  const i = sel, img = await call("page_image", i);
  if (sel === i) $("big").src = img;
}

async function showSaveRoot() { $("save-root").textContent = await call("save_root"); }

function showStart() {
  if (polling) { clearInterval(polling); polling = null; }
  $("review").hidden = true; $("start").hidden = false; $("cancel").hidden = true;
  $("progress").textContent = ""; $("testline").textContent = ""; $("warnings").innerHTML = "";
  $("path").value = ""; st = null;
}

async function cancelReading() {
  if (!(await call("cancel")).cancelled) return;
  $("cancel").disabled = true; $("progress").textContent = "Stopping…";
  if (polling) { clearInterval(polling); polling = null; }
  for (let i = 0; i < 100; i++) {  // up to 30 s
    const s = await call("state");
    if (!s.total) break;
    if (s.finished) { $("cancel").disabled = false; polling = setInterval(refresh, 500); refresh(); return; }
    await new Promise((r) => setTimeout(r, 300));
  }
  $("cancel").disabled = false;
  showStart();
}

async function setCategory(n) {
  if (!st || !st.finished) return;
  const p = st.pages[sel];
  let whole = false;
  if (p.group !== null) {
    const first = st.pages.findIndex((q) => q.group === p.group);
    if (first === sel && st.pages.filter((q) => q.group === p.group).length > 1)
      whole = confirm("Move the whole group (translation and original) to this file?");
  }
  st = await call("set_category", sel, n, whole);
  st.blockers = (await call("state", $("name").value)).blockers;
  render();
}

async function refresh() {
  st = await call("state", nameTouched ? $("name").value : null);
  render();
  if (st.finished && polling) { clearInterval(polling); polling = null; select(sel); }
}

function showReview() {
  $("start").hidden = true; $("review").hidden = false; $("saved").hidden = true;
  sel = 0; nameTouched = false; $("name").value = "";
  polling = setInterval(refresh, 500);
  refresh();
}

async function open(path) {
  if (!path) return;
  $("start-error").textContent = "";
  const r = await call("start", path);
  if (r.error) { $("start-error").textContent = r.error; return; }
  showReview();
}

document.addEventListener("DOMContentLoaded", async () => {
  await bridgeReady();
  cats = await call("categories");
  if ((await call("state")).total) showReview();  // the page was reloaded mid-review: carry on
  showSaveRoot();
  window.onDropped = (path, error) => {
    if (!$("review").hidden) return;
    if (error) { $("start-error").textContent = error; return; }
    open(path);
  };
  $("cancel").onclick = cancelReading;
  $("rotate").onclick = rotate;
  $("change-root").onclick = async () => {
    const r = await call("pick_save_root");
    if (r && r.error) alert(r.error);
    showSaveRoot();
  };
  $("about").onclick = async () => {
    const a = await call("about");
    alert(`Document Sorter ${a.version}\nWorks offline – nothing leaves this PC.\n\nSaves to: ${a.save_root}`);
  };
  $("open-pdf").onclick = async () => open(await call("pick_input", false));
  $("open-folder").onclick = async () => open(await call("pick_input", true));
  $("open-path").onclick = () => open($("path").value.trim());
  $("thumbs").onclick = (e) => { const t = e.target.closest(".thumb"); if (t) select(+t.dataset.i); };
  $("picker").onclick = (e) => { const b = e.target.closest("button"); if (b) setCategory(+b.dataset.n); };
  $("others").onclick = async () => { st = await call("put_remaining_in_others"); await refresh(); };
  $("name").oninput = async () => { nameTouched = true; await refresh(); };
  $("save").onclick = async () => {
    const r = await call("save", $("name").value);
    if (r.error) { alert(r.error); return; }
    await refresh();
  };
  const backToStart = async () => { await call("clear"); showStart(); };
  $("next").onclick = backToStart;
  $("back").onclick = backToStart;

  // Drag a page inside a file in the summary to reorder it.
  let dragI = null;
  $("files").addEventListener("dragstart", (e) => { dragI = +e.target.dataset.i; });
  $("files").addEventListener("dragover", (e) => { if (e.target.dataset.pos !== undefined) { e.preventDefault(); e.target.classList.add("drop"); } });
  $("files").addEventListener("dragleave", (e) => e.target.classList && e.target.classList.remove("drop"));
  $("files").addEventListener("drop", async (e) => {
    e.preventDefault();
    if (dragI === null || e.target.dataset.pos === undefined) return;
    const sameFile = e.target.parentElement.dataset.n == st.pages[dragI].category;
    if (sameFile) { st = await call("move_within_file", dragI, +e.target.dataset.pos); await refresh(); }
    dragI = null;
  });

  document.addEventListener("keydown", (e) => {
    if (!st || $("review").hidden || e.target.tagName === "INPUT") return;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") { e.preventDefault(); select(sel + 1); return; }
    if (e.key === "ArrowUp" || e.key === "ArrowLeft") { e.preventDefault(); select(sel - 1); return; }
    if (e.key === "r" || e.key === "R") { e.preventDefault(); rotate(); return; }
    const m = /^Digit([0-9])$/.exec(e.code);
    if (!m) return;
    let n = +m[1] === 0 ? 10 : +m[1];
    if (e.shiftKey) n = +m[1] === 0 ? 20 : 10 + +m[1];
    setCategory(n);
  });
});
