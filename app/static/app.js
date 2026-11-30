/* IntentGraph 界面脚本：查询、一轮澄清选择、排序前后对比与原文依据展示。
   只调用本地 /api 接口，无外部依赖；排序完全由后端计算，前端仅渲染与解释。 */
"use strict";

/* ---- 常量 ---- */

/* 问题和模拟样例的界面翻译，保留运行记录中的原文。 */
const TRANSLATIONS = {
  "Which approach would you like to focus on?": "你更想关注哪种研究方法？",
  "How is the data distributed across the participants?": "参与方之间的数据是如何分布的？",
  "Which research goal matters most for your search?": "你更关注哪个研究目标？",
  "Which task are you trying to solve?": "你希望解决哪类任务？",
  "Which application would you like to focus on?": "你更关注哪个应用方向？",
  "Which objective would you like to focus on?": "你更关注哪一个目标？",
  "Reduce model storage": "减少模型存储占用",
  "Reduce inference latency": "降低推理延迟",
  "Model compression for reducing storage requirements": "面向降低存储占用的模型压缩",
  "Model compression for reducing inference latency": "面向降低推理延迟的模型压缩"
};
const translate = value => TRANSLATIONS[value] || value;
function optionLabel(option, run = currentRun) {
  const chinese = run?.translation?.labels_zh?.[option.option_id] || translate(option.label);
  return chinese === option.label ? option.label : `${chinese}（${option.label}）`;
}
function optionIntent(option, run = currentRun) {
  const label = run?.translation?.labels_zh?.[option.option_id];
  return label ? `研究方向：${label}` : translate(option.intent_text || option.label);
}

/* 与后端 TF-IDF 重排相同的停用词口径，仅用于解释匹配概念，不参与排序。 */
const RERANK_STOPWORDS = new Set("a an and are as at be by for from in is it of on or that the this to with".split(" "));

/* 摘要关键词提取的英文停用词，仅用于「核查依据」抽屉里的展示性关键词。 */
const KEYWORD_STOPWORDS = new Set("about after based been between both demonstrate different from have into more most other paper present proposed results show study than that their these this those through using which with".split(" "));

/* ---- 页面状态 ---- */

/* 当前配置、最近一次运行与进行中的请求序号；
   originalOrder 记录主列表当前展示初始排序（true）还是最终排序（false）。 */
let config;
let currentRun = null;
let requestNumber = 0;
let busy = false;
let compareMode = false;
let originalOrder = false;

/* ---- DOM 工具 ---- */

const byId = id => document.getElementById(id);
const show = (id, visible) => { byId(id).hidden = !visible; };

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.classList.add("icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  svg.append(use);
  return svg;
}

function sourceLink(paper) {
  try {
    const url = new URL(paper.source);
    if (url.protocol === "http:" || url.protocol === "https:") return url.href;
  } catch (_) { /* 来源不一定是链接。 */ }
  return null;
}

/* ---- 运行数据取用 ---- */

const candidateMap = run => new Map(run.candidates.map(candidate => [candidate.paper.paper_id, candidate]));

function selectedOption(run) {
  return run.choice?.action === "select"
    ? (run.decision?.options || []).find(option => option.option_id === run.choice.option_id) || null
    : null;
}

const optionPaperCount = option => new Set(option.evidence.map(evidence => evidence.paper_id)).size;

/* 是否真正发生了重排：只有确认方向或对照重排策略才标注名次变化。 */
const rerankActive = run => run.status === "success" && (!!selectedOption(run) || run.method === "no_ask_rerank");

/* 用完整词展示标题和摘要中的匹配。 */
const tokenize = text => (text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).filter(term => !RERANK_STOPWORDS.has(term));

function matchedConcepts(run, paper) {
  const option = selectedOption(run);
  if (!option) return [];
  const paperTerms = new Set(tokenize(`${paper.title} ${paper.abstract}`));
  return [...new Set(tokenize(option.label))].filter(term => paperTerms.has(term)).slice(0, 4);
}

/* ---- 状态与意图文案 ---- */

/* 诚实的系统状态：按真实运行情况描述，不渲染「深度思考」。 */
function statusLine(run) {
  if (run.status === "awaiting_choice") {
    return {badge: "待确认", tone: "warn", text: "检测到多个可能方向，建议确认一次", note: run.decision?.reason || ""};
  }
  if (run.status === "error") {
    return {badge: "运行失败", tone: "warn", text: "本次运行失败", note: run.error?.message || "未生成有效的排序。"};
  }
  if (run.status === "empty") {
    return {badge: "无结果", tone: "neutral", text: "没有候选论文", note: run.decision?.reason || "可以换一种说法再试。"};
  }
  const option = selectedOption(run);
  if (option) {
    return {badge: "", tone: "", text: `已按「${optionLabel(option, run)}」重排`, note: "同一候选池内重排；仅使用标题、摘要与你确认的意图文本。"};
  }
  if (run.choice?.action === "skip") {
    return {badge: "已跳过", tone: "neutral", text: "用户选择跳过，保留原始排序", note: run.decision?.reason || ""};
  }
  if (run.choice?.action === "overview") {
    return {badge: "先看全貌", tone: "neutral", text: "用户选择先看全貌，保留原始排序", note: run.decision?.reason || ""};
  }
  if (run.method === "no_ask") {
    return {badge: "对照策略", tone: "neutral", text: "按对照策略直接返回结果", note: "当前策略不提问，保留检索得到的初始排序。"};
  }
  if (run.method === "no_ask_rerank") {
    return {badge: "对照策略", tone: "neutral", text: "不提问，仅按原查询重排", note: "对照策略：同一候选池，仅用原始查询重新打分。"};
  }
  return {badge: "无需澄清", tone: "", text: "本轮直接返回初始排序", note: run.decision?.reason || ""};
}

function intentText(run) {
  const option = selectedOption(run);
  if (option) return optionIntent(option, run);
  if (run.choice?.action === "overview") return "了解整体研究方向";
  return run.query.text;
}

function setStep(current) {
  ["step-search", "step-clarify", "step-results"].forEach((id, index) => {
    const step = byId(id);
    step.classList.toggle("active", index === current);
    step.classList.toggle("complete", index < current);
    if (index === current) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  });
}

function setBusy(value) {
  busy = value;
  byId("search-button").disabled = value || !config;
  byId("search-button-label").textContent = value ? "处理中…" : "开始检索";
  document.querySelectorAll(".option-button, #overview, .example-button, #retry-query, #search-source")
    .forEach(node => { node.disabled = value; });
  byId("search-form").setAttribute("aria-busy", String(value));
}

function showError(message) {
  byId("error-message").textContent = message;
  byId("error").hidden = false;
}

function clearError() {
  byId("error").hidden = true;
  byId("error-message").textContent = "";
}

/* ---- 本地 API ---- */

async function post(path, body) {
  const response = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "请求失败，请重试。");
  return result;
}

/* ---- 渲染：状态条 ---- */

function renderStatus(run) {
  const status = statusLine(run);
  byId("current-intent").textContent = intentText(run);
  const badge = byId("intent-status-badge");
  badge.textContent = status.badge;
  badge.className = "system-chip" + (status.tone ? ` ${status.tone}` : "");
  badge.hidden = !status.badge || !!selectedOption(run);
  byId("system-status").textContent = status.text;
  byId("system-reason").textContent = status.note;
  show("status-bar", true);
  byId("live-status").textContent = status.text;
}

/* ---- 渲染：澄清卡片 ---- */

function renderClarification(run) {
  byId("question").textContent = translate(run.decision.question);
  const container = byId("options");
  container.replaceChildren();
  const papers = candidateMap(run);
  for (const option of run.decision.options) {
    const card = element("div", undefined, "option");
    const button = element("button", undefined, "option-button");
    button.type = "button";
    const direction = element("div", undefined, "option-direction");
    direction.append(element("strong", optionLabel(option, run)));
    if (option.intent_text) direction.append(element("span", optionIntent(option, run), "option-meta"));
    button.append(direction, element("span", "按此方向重排", "option-select-indicator"));
    button.addEventListener("click", () => choose(run.run_id, "select", option.option_id));
    card.append(button);
    if (option.evidence.length) {
      const details = element("details", undefined, "option-evidence-details");
      details.append(element("summary", `选项依据（${optionPaperCount(option)} 篇论文原文）`));
      for (const evidence of option.evidence) {
        const block = element("div", undefined, "evidence-item");
        const candidate = papers.get(evidence.paper_id);
        block.append(element("p", (candidate && candidate.paper.title) || evidence.paper_id));
        block.append(element("blockquote", evidence.quote));
        details.append(block);
      }
      card.append(details);
    }
    container.append(card);
  }
}

/* ---- 渲染：论文条目与依据抽屉 ---- */

function deltaBadge(run, candidate, position) {
  const delta = candidate.initial_rank - position;
  const badge = element("span", undefined, `rank-delta${delta > 0 ? " up" : delta < 0 ? " down" : ""}`);
  if (delta !== 0) badge.append(icon("arrow"));
  badge.append(element("span", delta > 0 ? `+${delta}` : delta < 0 ? String(delta) : "—"));
  badge.title = delta > 0 ? `较初始排序上升 ${delta} 位` : delta < 0 ? `较初始排序下降 ${-delta} 位` : "名次不变";
  return badge;
}

function citingOptions(run, paperId) {
  return (run.decision?.options || []).filter(option => option.evidence.some(evidence => evidence.paper_id === paperId));
}

function buildDrawer(run, candidate) {
  const paper = candidate.paper;
  const drawer = element("div", undefined, "paper-inline-drawer");

  const facts = element("dl", undefined, "evidence-facts");
  const addFact = (term, value) => {
    const row = element("div");
    row.append(element("dt", term), element("dd", value));
    facts.append(row);
  };
  addFact("初始排名", `第 ${candidate.initial_rank} 位`);
  const finalIndex = run.final_order.indexOf(paper.paper_id);
  if (run.status === "success" && finalIndex >= 0) {
    const delta = candidate.initial_rank - (finalIndex + 1);
    addFact("最终排名", `第 ${finalIndex + 1} 位（${delta > 0 ? `上升 ${delta}` : delta < 0 ? `下降 ${-delta}` : "名次不变"}）`);
  }
  if (paper.source) addFact("来源", paper.source);

  const citing = citingOptions(run, paper.paper_id);
  if (citing.length) {
    drawer.append(element("p", "原文依据", "evidence-subtitle"));
    for (const option of citing) {
      for (const evidence of option.evidence.filter(item => item.paper_id === paper.paper_id)) {
        const card = element("div", undefined, "quote-card");
        card.append(element("span", `选项依据 · ${optionLabel(option, run)}`));
        card.append(element("blockquote", evidence.quote));
        drawer.append(card);
      }
    }
  } else if (run.decision?.options.length) {
    drawer.append(element("p", "原文依据", "evidence-subtitle"));
    drawer.append(element("p", "本轮澄清未引用这篇论文作为任何选项的代表文献。"));
  }

  const abstractText = paper.abstract.trim();
  if (abstractText) {
    const sentences = Array.from(new Intl.Segmenter(undefined, {granularity: "sentence"}).segment(paper.abstract), part => part.segment);
    const summary = sentences.find(sentence => /\b(we (?:propose|present|introduce|show)|this (?:paper|study) (?:presents|proposes|investigates))\b/i.test(sentence)) || sentences[0];
    drawer.append(element("p", "一句话概括", "evidence-subtitle"), element("p", summary.trim()));
    const terms = new Map();
    for (const term of paper.abstract.toLowerCase().match(/\b[a-z][a-z-]{3,}\b/g) || []) {
      if (!KEYWORD_STOPWORDS.has(term)) terms.set(term, (terms.get(term) || 0) + 1);
    }
    const keywords = [...terms.keys()].sort((a, b) => terms.get(b) - terms.get(a)).slice(0, 5);
    if (keywords.length) drawer.append(element("p", "摘要关键词", "evidence-subtitle"), element("p", keywords.join(" · ")));
    drawer.append(element("p", "摘要", "evidence-subtitle"));
    const abstract = element("div", undefined, "paper-abstract-full");
    abstract.append(element("p", paper.abstract));
    drawer.append(abstract);
  }

  drawer.append(facts);
  const option = selectedOption(run);
  const explanation = element("div", undefined, "ranking-explanation");
  if (rerankActive(run) && finalIndex >= 0) {
    const delta = candidate.initial_rank - (finalIndex + 1);
    const movement = delta > 0 ? `从第 ${candidate.initial_rank} 位上升到第 ${finalIndex + 1} 位`
      : delta < 0 ? `从第 ${candidate.initial_rank} 位下降到第 ${finalIndex + 1} 位`
        : `仍在第 ${finalIndex + 1} 位`;
    explanation.append(element("p", `重排后，这篇论文${movement}。`));
    const paperTerms = new Set(tokenize(`${paper.title} ${paper.abstract}`));
    const queryMatches = [...new Set(tokenize(run.query.text))].filter(term => paperTerms.has(term));
    explanation.append(element("p", `原查询匹配词：${queryMatches.join("、") || "无"}`));
    const concepts = matchedConcepts(run, paper);
    if (option) {
      explanation.append(element("p", `所选方向「${optionLabel(option, run)}」的匹配词：${concepts.join("、") || "无"}`));
    }
    explanation.append(element("p", "重排比较同一批候选论文的文本相关性，系统给出的原文引用用于佐证澄清选项。"));
  } else {
    explanation.textContent = "当前为检索得到的初始顺序。确认一个方向后，可在此查看重排带来的名次变化。";
  }
  drawer.append(explanation);
  return drawer;
}

function renderPaper(run, candidate, position, {titleTag = "h3", withDelta, withDrawer}) {
  const paper = candidate.paper;
  const item = element("li", undefined, "paper");

  const rankColumn = element("div", undefined, "paper-rank");
  rankColumn.append(element("span", String(position).padStart(2, "0"), "rank"));
  if (withDelta) rankColumn.append(deltaBadge(run, candidate, position));
  item.append(rankColumn);

  const content = element("div");
  const heading = element(titleTag, undefined, titleTag === "h3" ? "paper-title" : undefined);
  const href = sourceLink(paper);
  if (href) {
    const link = element("a", paper.title || "无标题");
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.append(icon("external"));
    heading.append(link);
  } else {
    heading.textContent = paper.title || "无标题";
  }
  content.append(heading);

  const meta = element("div", undefined, "paper-meta");
  meta.append(element("span", paper.paper_id));
  meta.append(element("span", `初始第 ${candidate.initial_rank} 位`));

  if (paper.abstract) content.append(element("p", paper.abstract, "paper-summary"));

  if (withDelta) {
    const concepts = matchedConcepts(run, paper);
    if (concepts.length) {
      const match = element("div", undefined, "paper-match");
      match.append(element("span", "匹配概念"));
      for (const concept of concepts) match.append(element("span", concept, "concept-chip"));
      match.title = "这些词来自你确认的意图文本，与该论文标题或摘要存在词面匹配，是重排分数的一部分依据。";
      content.append(match);
    }
  }

  if (withDrawer) {
    const footer = element("div", undefined, "paper-footer");
    const inspect = element("button", undefined, "paper-inspect-btn");
    inspect.type = "button";
    inspect.setAttribute("aria-expanded", "false");
    inspect.append(icon("quote"), element("span", "核查依据"));
    footer.append(meta, inspect);
    content.append(footer);
    item.append(content);
    inspect.addEventListener("click", () => {
      const alreadyOpen = !!item.querySelector(".paper-inline-drawer");
      item.querySelector(".paper-inline-drawer")?.remove();
      inspect.setAttribute("aria-expanded", String(!alreadyOpen));
      inspect.lastChild.textContent = alreadyOpen ? "核查依据" : "收起依据";
      if (!alreadyOpen) {
        item.append(buildDrawer(run, candidate));
        inspect.setAttribute("aria-expanded", "true");
      }
    });
  } else {
    item.append(content);
  }
  return item;
}

/* ---- 渲染：列表、对比与排序切换 ---- */

/* 排序切换按钮的按下状态与 originalOrder 保持一致。 */
function markOrder() {
  byId("initial-order").setAttribute("aria-pressed", String(originalOrder));
  byId("final-order").setAttribute("aria-pressed", String(!originalOrder));
}

function filterCandidates(papers) {
  const term = byId("filter-text").value.trim().toLowerCase();
  if (!term) return papers;
  return new Map([...papers].filter(([, {paper}]) =>
    `${paper.title} ${paper.abstract}`.toLowerCase().includes(term)
  ));
}

function visibleRanks(order, papers) {
  return order.map((id, index) => [papers.get(id), index + 1])
    .filter(([candidate]) => candidate).slice(0, 10);
}

function renderMainList(run) {
  const list = byId("paper-list");
  list.replaceChildren();
  const papers = filterCandidates(candidateMap(run));
  const awaiting = run.status === "awaiting_choice";
  const order = !originalOrder && !awaiting && run.final_order.length ? run.final_order : run.initial_order;
  for (const [candidate, position] of visibleRanks(order, papers)) {
    list.append(renderPaper(run, candidate, position, {
      titleTag: "h3", withDelta: !originalOrder && !awaiting && rerankActive(run), withDrawer: true
    }));
  }
}

function renderCompare(run) {
  const papers = filterCandidates(candidateMap(run));
  const fill = (listId, order, isFinal) => {
    const list = byId(listId);
    list.replaceChildren();
    for (const [candidate, position] of visibleRanks(order, papers)) {
      list.append(renderPaper(run, candidate, position, {
        titleTag: "h4", withDelta: isFinal && rerankActive(run), withDrawer: false
      }));
    }
  };
  fill("compare-initial-list", run.initial_order, false);
  fill("compare-final-list", run.final_order.length ? run.final_order : run.initial_order, true);
  const option = selectedOption(run);
  byId("final-label").textContent = option
    ? `澄清后 · 按「${optionLabel(option, run)}」重排`
    : run.method === "no_ask_rerank" ? "澄清后 · 仅按原查询重排" : "澄清后 · 保留初始排序";
  byId("final-note").textContent = option || run.method === "no_ask_rerank"
    ? "同一候选池，名次变化已标明"
    : "与初始排序一致";
}

function refreshFilter(run) {
  const term = byId("filter-text").value.trim();
  const count = filterCandidates(candidateMap(run)).size;
  byId("filter-summary").textContent = `「${term}」匹配 ${count} 篇候选${count > 10 ? "，各视图显示前 10 篇" : ""}`;
  show("filter-summary", Boolean(term));
  renderMainList(run);
  renderCompare(run);
}

function setView(compare) {
  compareMode = compare;
  show("order-tabs", !compare);
  byId("view-single").setAttribute("aria-pressed", String(!compare));
  byId("view-compare").setAttribute("aria-pressed", String(compare));
  show("paper-list", !compare);
  show("compare-view", compare);
}

/* ---- 渲染：结果区与意图映射 ---- */

function renderResults(run) {
  const awaiting = run.status === "awaiting_choice";
  const hasList = (awaiting || run.status === "success") && run.candidate_ids.length > 0;
  const count = run.candidate_ids.length;

  byId("candidate-count").textContent = `${count} 篇候选`;
  byId("filter-open").disabled = !hasList;
  document.querySelector(".view-toggle").hidden = !hasList;

  byId("download-log").hidden = awaiting;
  byId("download-log").href = `/api/log/${run.run_id}`;
  byId("download-log-label").textContent = run.synthetic ? "模拟运行日志" : "运行日志";
  byId("download-evaluation").hidden = awaiting || !run.pools_sha256 || !["success", "error", "empty"].includes(run.status);
  byId("download-evaluation").href = `/api/evaluation/${run.run_id}`;
  show("run-details", !awaiting);

  const meta = byId("run-meta");
  meta.replaceChildren();
  const fields = [
    ["用户输入", run.input_text || run.query.text], ["检索查询", run.query.text], ["策略", run.method], ["状态", run.status],
    ["澄清判断", run.decision?.reason || "未生成决策"],
    ["系统计算", `${run.timings_ms.system_total} ms`], ["用户等待", `${run.timings_ms.user_wait} ms`],
    ["论文来源", sourceName(run.data_mode)], ["数据版本", run.dataset_version], ["运行 ID", run.run_id]
  ];
  fields.forEach(([term, value]) => { meta.append(element("dt", term), element("dd", value)); });

  const hasGraph = !!(run.decision?.ask && (run.decision.options || []).some(option => option.evidence.length));
  byId("graph-open").hidden = !hasGraph;
  byId("sidebar-graph-btn").disabled = !hasGraph;

  show("results-empty", !hasList);
  if (hasList) {
    refreshFilter(run);
    setView(false);
    byId("list-note").textContent = awaiting
      ? "当前为检索得到的初始顺序；确认方向后将在此处更新。"
      : count > 10
        ? `页面各视图显示前 10 篇，完整排序（共 ${count} 篇）保存在运行记录中。`
        : `共 ${count} 篇候选，已全部显示；所有视图使用同一候选池。`;
    byId("list-note").hidden = false;
  } else {
    show("filter-summary", false);
    byId("paper-list").replaceChildren();
    byId("compare-initial-list").replaceChildren();
    byId("compare-final-list").replaceChildren();
    show("paper-list", true);
    show("compare-view", false);
    byId("list-note").hidden = true;
    const failed = run.status === "error";
    byId("empty-title").textContent = failed ? "本次运行失败" : "没有找到候选论文";
    byId("empty-description").textContent = failed
      ? (run.error?.message || "请调整检索问题后重试。")
      : "换一种说法，或检查数据来源后再试。";
  }
  show("results", true);
}

function buildGraph(run) {
  const content = byId("graph-content");
  content.replaceChildren();
  const papers = candidateMap(run);
  const options = run.decision?.options || [];
  content.append(element("p", `共 ${options.length} 个方向，连线指向作为依据的候选论文。`, "graph-summary"));
  for (const option of options) {
    const row = element("div", undefined, "relation-row");
    const intent = element("div", undefined, "relation-intent");
    intent.append(element("h3", optionLabel(option, run)));
    if (option.intent_text) intent.append(element("p", optionIntent(option, run)));
    intent.append(element("p", `基于 ${optionPaperCount(option)} 篇相关论文`));
    row.append(intent, icon("arrow"));
    const papersList = element("ul", undefined, "relation-papers");
    for (const evidence of option.evidence) {
      const entry = element("li", undefined, "relation-paper");
      const candidate = papers.get(evidence.paper_id);
      entry.append(element("h4", (candidate && candidate.paper.title) || evidence.paper_id));
      entry.append(element("blockquote", evidence.quote));
      papersList.append(entry);
    }
    row.append(papersList);
    content.append(row);
  }
}

function render(run) {
  originalOrder = run.status === "awaiting_choice";
  byId("final-order").disabled = originalOrder;
  markOrder();
  currentRun = run;
  byId("result-source").textContent = `本轮来源：${sourceName(run.data_mode)}` +
    (run.data_mode === "acemap" ? `；在线返回 ${run.candidate_ids.length} 篇候选，${run.retrieval_metadata?.missing_abstracts || 0} 篇未提供摘要。` : "");
  show("result-source", true);
  updateModeBadge(run.data_mode);
  const translation = run.translation;
  byId("translation-note").textContent = [
    translation?.applied ? `已将中文转换为英文检索：${run.query.text}` : "",
    translation?.warning ? `方向翻译暂不可用：${translation.warning}` : ""
  ].filter(Boolean).join("；");
  show("translation-note", !!byId("translation-note").textContent);
  const awaiting = run.status === "awaiting_choice";
  show("welcome", false);
  show("loading", false);
  show("steps", true);
  setStep(awaiting ? 1 : 2);
  renderStatus(run);
  renderResults(run);

  if (awaiting) {
    renderClarification(run);
    show("clarification", true);
  } else {
    byId("options").replaceChildren();
    show("clarification", false);
  }

  if (run.status === "error") showError(run.error?.message || "本次运行失败。");
  if (!byId("graph-open").hidden) buildGraph(run);
  byId(awaiting ? "question" : "results-title").focus({preventScroll: true});
}

/* ---- 交互动作 ---- */

async function search(event) {
  event?.preventDefault();
  if (busy || !config || !byId("search-form").reportValidity()) return;
  const token = ++requestNumber;
  const previous = currentRun?.run_id;
  currentRun = null;
  byId("filter-text").value = "";
  byId("filter-open").disabled = true;
  byId("sidebar-graph-btn").disabled = true;
  document.body.classList.add("has-run");
  clearError();
  show("translation-note", false);
  show("result-source", false);
  byId("options").replaceChildren();
  show("clarification", false);
  show("results", false);
  show("status-bar", false);
  show("welcome", false);
  show("steps", true);
  setStep(0);
  show("loading", true);
  setBusy(true);
  try {
    const run = await post("/api/search", {text: byId("query").value, method: byId("method").value, previous_run_id: previous || null, source: byId("search-source").value});
    if (token === requestNumber) render(run);
  } catch (error) {
    if (token === requestNumber) {
      show("loading", false);
      show("steps", false);
      byId("paper-list").replaceChildren();
      showError(error.message);
    }
  } finally {
    if (token === requestNumber) setBusy(false);
  }
}

async function choose(runId, action, optionId = null) {
  if (busy || !currentRun || currentRun.run_id !== runId || currentRun.status !== "awaiting_choice") return;
  const token = requestNumber;
  clearError();
  byId("choice-progress").hidden = false;
  setBusy(true);
  try {
    const run = await post("/api/choice", {run_id: runId, action, option_id: optionId});
    if (token === requestNumber) render(run);
  } catch (error) {
    if (token === requestNumber) showError(error.message);
  } finally {
    if (token === requestNumber) { setBusy(false); byId("choice-progress").hidden = true; }
  }
}

function focusQuery() {
  const query = byId("query");
  query.focus();
  query.select();
  query.scrollIntoView({block: "center"});
}

function openGraph() {
  if (!currentRun) return;
  buildGraph(currentRun);
  byId("graph-dialog").showModal();
}

/* ---- 论文来源 ---- */
function sourceName(mode) {
  return {local_corpus: "本地论文库", acemap: "Acemap 在线搜索", frozen_pool: "固定评测池", synthetic: "模拟样例"}[mode] || mode;
}
function updateModeBadge(mode) {
  const badge = byId("mode-badge");
  badge.hidden = false;
  badge.textContent = sourceName(mode);
  badge.classList.toggle("real", mode !== "synthetic");
}
function renderSourceSettings() {
  const selected = config.sources.find(source => source.id === byId("search-source").value);
  byId("source-note").textContent = selected.id === "acemap"
    ? "在线模式将检索词发送至 Acemap；需要网络连接。"
    : "本地模式无需联网检索论文。";
  byId("help-mode").textContent = selected.label;
  byId("examples").replaceChildren();
  for (const example of selected.examples) {
    const button = element("button", example.label, "example-button");
    button.type = "button";
    button.dataset.exampleLabel = example.label;
    button.addEventListener("click", () => { byId("query").value = example.text; search(); });
    byId("examples").append(button);
  }
}
byId("search-source").addEventListener("change", renderSourceSettings);

/* ---- 主题 ---- */
function setTheme(theme) {
  const selected = theme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = selected;
  const next = selected === "light" ? "深色主题" : "浅色主题";
  byId("theme-toggle").textContent = next;
  byId("theme-toggle").setAttribute("aria-label", `切换到${next}`);
  document.querySelector('meta[name="theme-color"]').content = selected === "light" ? "#f6f7f9" : "#1d1e20";
  try { localStorage.setItem("intentgraph-theme", selected); } catch (_) { /* Storage may be disabled. */ }
}
let savedTheme = "dark";
try { savedTheme = localStorage.getItem("intentgraph-theme") || "dark"; } catch (_) { /* Keep default. */ }
setTheme(savedTheme);
byId("theme-toggle").addEventListener("click", () =>
  setTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light"));

/* ---- 事件绑定 ---- */

byId("search-form").addEventListener("submit", search);
byId("overview").addEventListener("click", () => currentRun && choose(currentRun.run_id, "overview"));
byId("retry-query").addEventListener("click", focusQuery);
byId("rail-search").addEventListener("click", focusQuery);
byId("filter-open").addEventListener("click", () => byId("filter-dialog").showModal());
byId("filter-text").addEventListener("input", () => currentRun && refreshFilter(currentRun));
byId("filter-clear").addEventListener("click", () => {
  byId("filter-text").value = "";
  if (currentRun) refreshFilter(currentRun);
  byId("filter-text").focus();
});
byId("view-single").addEventListener("click", () => setView(false));
byId("view-compare").addEventListener("click", () => setView(true));
byId("graph-open").addEventListener("click", openGraph);
byId("navigation-open").addEventListener("click", () => byId("navigation-dialog").showModal());
byId("sidebar-graph-btn").addEventListener("click", () => {
  byId("navigation-dialog").close();
  openGraph();
});
byId("help-open").addEventListener("click", () => {
  byId("navigation-dialog").close();
  byId("help-dialog").showModal();
});
document.querySelectorAll("dialog .dialog-close").forEach(button =>
  button.addEventListener("click", event => event.target.closest("dialog").close()));
document.querySelectorAll("dialog").forEach(dialog =>
  dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); }));
for (const id of ["initial-order", "final-order"]) {
  byId(id).addEventListener("click", () => {
    originalOrder = id === "initial-order";
    markOrder();
    if (currentRun) renderMainList(currentRun);
  });
}
byId("settings-open").addEventListener("click", () => byId("settings-dialog").showModal());
/* 策略选择原配合顶栏 strategy-label 与折叠面板；改版后选择即关闭设置对话框。 */
byId("method").addEventListener("change", event => event.target.closest("dialog")?.close());

/* ---- 初始化：加载配置后启用检索 ---- */

(async () => {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error("无法加载本地应用配置。");
    config = await response.json();
    byId("mode-note").textContent = config.label;
    updateModeBadge(config.mode);
    for (const source of config.sources) {
      const option = element("option", sourceName(source.id));
      option.value = source.id;
      byId("search-source").append(option);
    }
    show("source-controls", config.sources.length > 1 || config.mode === "acemap");
    renderSourceSettings();
    if (config.mode === "synthetic") {
      byId("method-note").textContent = "模拟模式复用同一个预设问题，仅用于验证界面与重排，不用于比较提问算法。";
    }
    setBusy(false);
  } catch (error) {
    showError(`${error.message} 请确认 Python 服务仍在运行，刷新页面后重试。`);
  }
})();

