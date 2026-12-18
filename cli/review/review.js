"use strict";

const $ = (s) => document.querySelector(s);
const slots = {body:"身体",face:"面部",feet:"脚部",hair:"头发",hat:"帽子",horn:"角饰",mask:"面具",neck:"颈部",prop:"道具",wing:"翅膀"};
const kinds = {season:"季节",event:"活动",permanent:"常驻",collab:"独立联动",other:"其他"};
const pageSize = 50;
const tabs = [...document.querySelectorAll("nav button")];
const filters = ["slot", "kind", "source", "season"];
const checks = {
  cross:"跨部位同号", variants:"同号不同图", identical:"重复图", metadata:"客户端字段变化",
  unnamed:"缺失内部名", recoverable:"可从客户端恢复", unresolved:"来源待确认",
  slot:"部位冲突", source:"季节与归属不一致", unmatched:"客户端未匹配"
};
const clientFields = ["type", "internal_name", "icon", "mesh", "season"];
const systemDark = matchMedia("(prefers-color-scheme: dark)");
const byId = new Map();
let state, records = [], results = [], page = 0, filter = "all", selected;
let dirty = false, busy = false, toastTimer;

function applyTheme() {
  const pref = $("#theme").value;
  document.documentElement.dataset.theme = pref === "auto" ? (systemDark.matches ? "dark" : "light") : pref;
}
$("#theme").value = localStorage.getItem("review-theme") || "auto";
$("#theme").onchange = () => {
  localStorage.setItem("review-theme", $("#theme").value);
  applyTheme();
};
systemDark.addEventListener("change", applyTheme);
applyTheme();

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function message(title, detail) {
  $("#message h2").textContent = title;
  $("#message p").textContent = detail;
  $("#message").showModal();
}
$("#message button").onclick = () => $("#message").close();

async function showFontStatus() {
  const button = $("#fontStatus");
  let loaded = false;
  try {
    const faces = await document.fonts.load('15px "LXGW WenKai Mono"', "装扮校对台");
    loaded = faces.some(face => face.status === "loaded");
  } catch {
    // 字体缺失或浏览器阻止网页字体时，仍允许正常校对。
  }
  button.textContent = loaded ? "霞鹜文楷已加载" : "系统字体 · 查看原因";
  button.classList.toggle("warning", !loaded);
  button.title = "查看字体加载情况";
  button.onclick = () => message(button.textContent, (loaded
    ? "已从本机加载 LXGW WenKai Mono。浏览器的字体偏好或扩展仍可能替换网页字体。"
    : "未能加载本机字体。请确认运行的是新版校对台，仓库内的字体文件存在，并检查扩展是否阻止了网页字体。") +
    "\n\n在 Firefox 的「设置 → 常规 → 字体 → 高级」中，可以查看是否允许网页选择自己的字体。");
  button.disabled = false;
}
showFontStatus();

function toast(text) {
  clearTimeout(toastTimer);
  $("#toast").textContent = text;
  $("#toast").hidden = false;
  toastTimer = setTimeout(() => { $("#toast").hidden = true; }, 2400);
}

async function api(path, data) {
  const response = await fetch("/api/" + path, data ? {
    method: "POST", headers: {"Content-Type":"application/json", "X-Cosmetic-Review":"1"},
    body: JSON.stringify(data)
  } : {});
  const json = await response.json();
  if (!response.ok) throw new Error(typeof json.detail === "string" ? json.detail : "请检查填写的内容或服务状态。");
  return json;
}

function classify(row) {
  const rule = state.sources[row.season];
  if (rule && rule[0] === row.source_type && (!row.name_cn_source || rule.slice(1).includes(row.name_cn_source))) {
    return rule[1];
  }
  if (row.source_type === "event" && row.name_cn_source === "万圣节") return state.sources.mischief_[1];
  if (row.source_type === "permanent") return "常驻";
  return row.name_cn_source;
}

function inspect(slot, row, match) {
  const flags = [];
  const fields = match?.fields;
  if (!row.internal_name) flags.push("unnamed");
  if (row.source_type === "other") flags.push("unresolved");
  if (fields && fields.type !== slot) flags.push("slot");
  if (fields?.type === slot && (!row.internal_name || row.internal_name === fields.internal_name) &&
      clientFields.some(k => k !== "type" && !row[k] && fields[k])) flags.push("recoverable");
  if (!match && state.client_count !== null) flags.push("unmatched");
  const rule = match ? match.rule : state.sources[row.season];
  if ((fields && row.season !== fields.season) || (rule && (row.source_type !== rule[0] ||
      (row.name_cn_source && !rule.slice(1).includes(row.name_cn_source))))) flags.push("source");
  return flags;
}

function showComparison({row, slot, flags, match}) {
  const panel = $("#comparison"), table = $("#compareTable");
  table.replaceChildren();
  const problems = flags.filter(k => k !== "unresolved");
  const loaded = state.client_count !== null;
  const current = {...row, type:slot};
  const fields = match?.fields;
  const different = fields && clientFields.some(k => current[k] !== fields[k]);
  const warning = problems.length > 0 || different;
  panel.classList.toggle("warning", warning);
  $("#matchStatus").textContent = !loaded ? "客户端未连接 · 查看用法" :
    problems.length ? problems.map(k => checks[k]).join(" · ") :
    different ? "客户端字段有差异" : "客户端字段一致 · 查看对照";
  const hint = $("#matchHint");
  if (!loaded) {
    hint.textContent = "启动 start-webui 时加上 -g 指定游戏目录，即可对比客户端定义。";
    return;
  }
  if (!match) {
    hint.textContent = "本次读取的客户端中没有匹配定义，保留正式库记录。";
    return;
  }
  hint.textContent = flags.includes("slot") ? "该 ID 在客户端属于「" + slots[fields.type] + "」，保留当前部位的历史记录。" :
    match.rule ? "来源建议为「" + match.rule[1] + "」，类别为 " + match.rule[0] + "。" :
    "客户端未提供可直接归类的来源键。";
  table.append(node("b", "正式库"), node("b", "客户端"));
  for (const key of clientFields) {
    table.append(node("strong", key), node("span", current[key] || '""'),
      node("span", fields[key] || '""', current[key] !== fields[key] ? "different" : ""));
  }
  if (match.rule) {
    table.append(node("strong", "source_type · 规则推导"), node("span", row.source_type),
      node("span", match.rule[0], row.source_type !== match.rule[0] ? "different" : ""));
  }
}

function changed(item) {
  const saved = state.suggestions[item.key];
  return !!saved && (saved.old_name_cn !== item.row.name_cn || saved.internal_name !== item.row.internal_name);
}

function icon(item, big = false) {
  if (!item.icon) return node("span", big ? "暂无图标" : "缺图");
  const image = node("img");
  image.alt = "";
  image.loading = big ? "eager" : "lazy";
  image.src = "/api/icon/" + item.slot + "/" + item.row.id;
  image.onerror = () => image.replaceWith(node("span", "缺图"));
  return image;
}

function replaceOptions(id, options) {
  const select = $("#" + id);
  const current = select.value;
  select.replaceChildren(select.options[0], ...options);
  select.value = [...select.options].some(o => o.value === current) ? current : "";
}

function setOptions(id, values) {
  replaceOptions(id, values.map(([value, label]) => new Option(label, value || "-")));
}

const sortNames = new Intl.Collator("zh-CN", {numeric:true}).compare;

function updateSources() {
  const selectedKind = $("#kind").value;
  const pool = records.filter(item => !selectedKind || item.kind === selectedKind);
  const groups = [];
  for (const [kind, label] of Object.entries(kinds)) {
    const items = pool.filter(item => item.kind === kind);
    if (!items.length) continue;
    const group = node("optgroup");
    group.label = label + " · " + kind + "（" + items.length + "）";
    const names = [...new Set(items.map(item => item.source))].sort(sortNames);
    for (const name of names) {
      const title = name || (kind === "other" ? "归属未定" : "未标明来源");
      // 同名或空白来源也只匹配本组，空字符串专用于“全部”。
      group.append(new Option(title, kind + ":" + name));
    }
    groups.push(group);
  }
  replaceOptions("source", groups);
  const seasons = [...new Set(pool.map(item => item.season))].sort(sortNames);
  setOptions("season", seasons.map(v => [v, v || "空 season"]));
}

function fits(item, mode) {
  if (mode === "edits") return !!state.suggestions[item.key];
  if (mode === "pending") return item.row.name_cn === "【待标】";
  if (mode === "missing") return !item.icon;
  if (mode === "stale") return changed(item);
  return true;
}

function updateResults(reset = true) {
  if (!state) return;
  const words = $("#q").value.trim().toLowerCase().split(/\s+/);
  const values = filters.map(key => [key === "source" ? "sourceKey" : key, $("#" + key).value]);
  const audit = $("#audit").value;
  $("#audit").classList.toggle("filtered", !!audit);
  const pool = records.filter(item => {
    if (audit && !item.flags.includes(audit)) return false;
    if (values.some(([key,v]) => v && (item[key] || "-") !== v)) return false;
    const saved = state.suggestions[item.key];
    const text = saved ? item.text + " " + (saved.new_name_cn + " " + saved.note).toLowerCase() : item.text;
    return words.every(word => text.includes(word));
  });
  for (const tab of tabs) {
    const mode = tab.dataset.filter;
    const count = pool.filter(item => fits(item, mode)).length;
    tab.querySelector("b").textContent = count.toLocaleString("en-US");
    tab.classList.toggle("active", mode === filter);
    tab.setAttribute("aria-pressed", mode === filter);
    tab.hidden = mode === "stale" && !count && mode !== filter;
  }
  results = pool.filter(item => fits(item, filter));
  if (reset) page = 0;
  page = Math.min(page, Math.max(0, Math.ceil(results.length / pageSize) - 1));
  const visible = results.slice(page * pageSize, (page + 1) * pageSize);
  if (!dirty && !busy && !visible.includes(selected)) showDetails(visible[0]);
  drawList(reset);
}

function drawList(reset) {
  const start = page * pageSize;
  const visible = results.slice(start, start + pageSize);
  const list = $("#list");
  const scrollTop = reset ? 0 : list.scrollTop;
  list.replaceChildren();
  for (const item of visible) {
    const {key, row, slot, kind} = item;
    const button = node("button", undefined, "row grid");
    button.dataset.key = key;
    button.setAttribute("aria-current", selected === item);
    const identity = node("span", undefined, "identity");
    const thumbnail = node("span", undefined, "thumb");
    thumbnail.append(icon(item));
    const name = node("span", row.name_cn, "name");
    name.append(node("small", row.id, "id"));
    if (item.flags.includes("slot")) name.append(node("small", "部位冲突", "warning"));
    identity.append(thumbnail, name);
    const suggestion = state.suggestions[key];
    const edit = node("span", suggestion?.new_name_cn || "—", suggestion ? "edited" : "muted");
    if (changed(item)) edit.append(node("small", " · 需复核", "warning"));
    button.append(identity, node("span", slots[slot] || slot), node("span", kinds[kind], "badge " + kind), edit);
    button.onclick = () => select(item);
    list.append(button);
  }
  if (!visible.length) list.append(node("div", "没有匹配的装扮，试试重置筛选。", "empty"));
  list.scrollTop = scrollTop;
  $("#range").textContent = results.length ? (start + 1) + " – " + (start + visible.length) + " / " + results.length + " 条" : "0 条";
  $("#page").textContent = (page + 1) + " / " + Math.max(1, Math.ceil(results.length / pageSize));
  $("#prev").disabled = page === 0;
  $("#next").disabled = start + pageSize >= results.length;
}

function showDetails(item) {
  selected = item;
  dirty = false;
  $("article").hidden = !item;
  $("#intro").hidden = !!item;
  if (!item) {
    $("#detail").classList.remove("open");
    return;
  }
  const {key, row, slot, kind} = item;
  showComparison(item);
  const saved = state.suggestions[key];
  $("#title").textContent = row.name_cn;
  $("#tags").textContent = [...new Set([slots[slot], kinds[kind], item.source].filter(Boolean))].join("  /  ");
  $("#identity").textContent = slot + " · " + row.id;
  $("#preview").replaceChildren(icon(item, true));
  $("#name").value = saved?.new_name_cn || "";
  $("#note").value = saved?.note || "";
  $("#remove").hidden = !saved;
  $("#conflict").hidden = !changed(item);
  $("#conflict").textContent = changed(item) ? "正式记录已变化。提议时原名为「" + saved.old_name_cn + "」，请核对后重新保存。" : "";
  $("#fields").replaceChildren();
  for (const [field,value] of Object.entries(row)) {
    $("#fields").append(node("dt", field), node("dd", value === "" ? '""' : value, value === "" ? "muted" : ""));
  }
  $("#detail").scrollTop = 0;
  validate();
}

function validate() {
  if (!selected) return;
  const saved = state.suggestions[selected.key];
  const name = $("#name").value.trim();
  const note = $("#note").value.trim();
  dirty = name !== (saved?.new_name_cn || "") || note !== (saved?.note || "");
  const same = name === selected.row.name_cn;
  $("#save").disabled = busy || !name || same || (!dirty && !changed(selected));
  $("#remove").disabled = busy;
  $("#status").textContent = busy ? "正在保存…" : same ? "建议新名需与现名不同" :
    dirty ? "尚未保存，仅会写入建议文件" :
    saved ? "已保存 · " + new Date(saved.updated_at).toLocaleString("zh-CN") : "仅写入本地建议文件，不会修改正式库";
}

function canLeave() {
  return !busy && (!dirty || confirm("当前建议尚未保存，放弃输入吗？"));
}

function select(item) {
  if (busy) return;
  if (selected !== item) {
    if (!canLeave()) return;
    showDetails(item);
    for (const row of document.querySelectorAll(".row")) row.setAttribute("aria-current", row.dataset.key === item.key);
  }
  $("#detail").classList.add("open");
}

async function save(action) {
  if (busy || !selected || (action === "save" && $("#save").disabled)) return;
  if (action === "remove" && !confirm("撤回这条建议及备注？正式名称不受影响。")) return;
  busy = true;
  validate();
  $("#name").readOnly = $("#note").readOnly = true;
  try {
    const response = await api("suggestions", {
      action, slot:selected.slot, id:selected.row.id, revision:state.revision,
      new_name_cn:$("#name").value, note:$("#note").value
    });
    Object.assign(state, response);
    busy = false;
    showDetails(selected);
    updateResults(false);
    toast(action === "save" ? "已保存到建议文件" : "已撤回建议");
  } catch (error) {
    message("未能保存，输入已保留", error.message);
  } finally {
    busy = false;
    $("#name").readOnly = $("#note").readOnly = false;
    validate();
  }
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("已复制到剪贴板");
  } catch {
    message("请手动复制", text);
  }
}

$("form").onsubmit = event => { event.preventDefault(); save("save"); };
$("#name").oninput = $("#note").oninput = validate;
$("#remove").onclick = () => save("remove");
$("#fill").onclick = () => {
  if (busy) return;
  $("#name").value = selected.row.name_cn;
  $("#name").select();
  validate();
};
$("#copyJson").onclick = () => copy(JSON.stringify(selected.row, null, 2));
$("#handoff").onclick = () => {
  if (!state) return;
  const count = Object.keys(state.suggestions).length;
  if (dirty) return toast("请先保存当前建议");
  if (!count) return toast("先选中装扮并保存建议，再复制给 Agent");
  copy("请查看 " + state.draft_path + " 中的 " + count +
    " 条改名建议。按部位和 ID 核对原名与内部名，列出冲突和拟修改的字段，先给我看差异。");
};
$("#back").onclick = () => $("#detail").classList.remove("open");
$("#stop").onclick = async () => {
  if (!canLeave() || !confirm("结束本机校对服务？已保存的建议会保留。")) return;
  try {
    await api("stop", {});
    dirty = false;
    document.body.replaceChildren(node("div", "校对服务已结束，已保存的建议仍在本地。可以关闭此页。", "empty"));
  } catch (error) {
    message("无法连接校对服务", error.message);
  }
};

$("#audit").onchange = () => updateResults();
for (const tab of tabs) tab.onclick = () => {
  filter = tab.dataset.filter;
  updateResults();
};
for (const field of filters) $("#" + field).onchange = () => {
  if (field === "kind") updateSources();
  updateResults();
};
$("#clear").onclick = () => {
  filter = "all";
  $("#q").value = "";
  $("#audit").value = "";
  for (const field of filters) $("#" + field).value = "";
  updateSources();
  updateResults();
};
$("#q").oninput = () => updateResults();
function turn(delta) {
  if (!canLeave()) return;
  page += delta;
  dirty = false;
  updateResults(false);
  $("#list").scrollTop = 0;
}
$("#prev").onclick = () => turn(-1);
$("#next").onclick = () => turn(1);
window.addEventListener("beforeunload", event => {
  if (dirty || busy) { event.preventDefault(); event.returnValue = true; }
});
document.addEventListener("keydown", event => {
  if (event.isComposing || $("#message").open || !state || busy || !$("main")) return;
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    save("save");
    return;
  }
  if (event.target.matches("input,textarea,select")) return;
  if (event.key === "/") { event.preventDefault(); $("#q").focus(); return; }
  if (!["ArrowUp","ArrowDown"].includes(event.key) || !results.length) return;
  event.preventDefault();
  const index = results.indexOf(selected) + (event.key === "ArrowDown" ? 1 : -1);
  if (!results[index] || !canLeave()) return;
  page = Math.floor(index / pageSize);
  showDetails(results[index]);
  drawList(false);
  $('.row[aria-current="true"]').scrollIntoView({block:"nearest"});
});

async function start() {
  state = await api("catalog");
  $("#version").textContent = state.version;
  $("#file").title = state.draft_path;
  const {issues, candidates, records: count, unique_ids: ids} = state.audit;
  $("#inspect").onclick = () => $("#report").showModal();
  $("#totals").textContent = count + " 条映射 · " + ids + " 个 ID · " +
    (state.client_count === null ? "使用 -g 指定游戏目录以检查客户端" : candidates.length + " 条新候选");
  for (const item of candidates) {
    $("#candidates").append(node("p", [slots[item.slot], item.id, item.internal_name, item.season,
      item.icon, item.conflict ? "跨部位冲突" : ""].filter(Boolean).join(" · ")));
  }
  for (const group of Object.values(state.groups)) {
    $("#groups").append(node("p", group.display_cn + " · " + kinds[group.type] + " · " +
      group.keys.join(" / ") + " · 关键词 " + group.keywords_cn.join("、")));
  }
  $("#orphans").textContent = issues.orphans.join(" · ") || "无";
  const icons = new Set(state.icons);
  records = Object.entries(state.rows).map(([key,row]) => {
    const slot = key.split(":")[0];
    const match = state.comparisons[key];
    const flags = inspect(slot, row, match);
    for (const issue of ["cross", "variants", "identical", "metadata"]) {
      if (issues[issue]?.includes(key)) flags.push(issue);
    }
    const canonical = match && state.rows[match.fields.type + ":" + row.id];
    const source = classify(row) || (canonical && canonical.source_type === row.source_type &&
      canonical.internal_name === row.internal_name ? classify(canonical) : "");
    const kind = row.source_type;
    const rule = source === state.sources.mischief_[1] ? state.sources.mischief_ : state.sources[row.season];
    const aliases = rule && rule[0] === kind && rule.slice(1).includes(row.name_cn_source) ?
      rule.slice(1).map(prefix => prefix + row.name_cn_self) : [];
    const text = [key, slots[slot], source, kinds[kind], kind === "other" ? "归属未定" : "",
      ...aliases, ...Object.values(row)].join(" ").toLowerCase();
    return {key,row,slot,kind,match,flags,season:row.season,source,sourceKey:kind + ":" + source,text,icon:icons.has(key)};
  });
  // 先展示有图且已命名的装扮，同组沿用正式库顺序。
  records.sort((a,b) => Number(b.icon) - Number(a.icon) ||
    Number(fits(a, "pending")) - Number(fits(b, "pending")));
  for (const item of records) byId.set(item.key, item);
  setOptions("slot", Object.entries(slots));
  for (const [value, label] of Object.entries(checks)) {
    const count = records.filter(item => item.flags.includes(value)).length;
    const unavailable = state.client_count === null && ["slot","recoverable","unmatched","metadata"].includes(value);
    const option = new Option(label + (unavailable ? " · 未连接" : "（" + count + "）"), value);
    option.disabled = unavailable;
    $("#audit").add(option);
  }
  setOptions("kind", Object.entries(kinds).map(([v,t]) => [v, t + " · " + v]));
  updateSources();
  updateResults();
  const missing = Object.keys(state.suggestions).filter(key => !byId.has(key));
  if (missing.length) message("有建议对应的装扮已不在当前库中", "原建议已保留，请核对 " + missing.join("、"));
}
start().catch(error => message("读取失败", error.message));
