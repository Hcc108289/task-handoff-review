"use strict";
// The generated offline page provides only frozen, fictional CLI projections.
const q = (s) => document.querySelector(s);
const label = (s, t) => { q(s).textContent = t; };
const link = (s, p, text) => {
  const node = q(s);
  node.href = p;
  if (text) node.textContent = text;
};

let current = "initial";
let pending = null;

const say = (message) => {
  q("#announcement").textContent = message;
};

function draw() {
  const state = kit.states[current];
  document.documentElement.dataset.rehearsalState = current;
  label("#scope-title", state.goal);
  label("#last-confirmed", state.confirmed);
  label("#decision-owner", state.owner);
  label("#next-step", state.next);
  label("#branch-caption", state.branch);
  label("#cost-hint", state.cost);
  link("#state-receipt", state.receipt, "查看这一步的真实回执");
  q("#steps").replaceChildren(...state.tasks.map((item) => {
    const article = document.createElement("article");
    article.dataset.status = item.kind;
    const st = document.createElement("span");
    st.className = "status-word";
    st.textContent = item.status;
    const title = document.createElement("h3");
    title.textContent = item.name;
    const body = document.createElement("p");
    body.textContent = item.hint;
    article.append(st, title, body);
    if (item.path) {
      const a = document.createElement("a");
      a.href = item.path;
      a.textContent = item.link;
      article.append(a);
    }
    return article;
  }));
  q("#handoff").hidden = current !== "initial";
  q("#preview").hidden = current === "applied";
  q("#undo").hidden = current !== "applied";
  q("#pending-box").hidden = pending === null;
  q("#handoff").disabled = pending !== null;
  q("#preview").disabled = pending !== null;
  q("#undo").disabled = pending !== null;
  q("#controls").hidden = false;
  if (pending !== null) {
    const plan = kit.plans[pending];
    label("#pending-title", plan.title);
    const mustResume = pending === "change" && current === "initial";
    label("#pending-caption", mustResume ? "断线时仍可看预览，但需要先关闭预览，再核对接力，才能确认。"+plan.detail : plan.detail);
    q("#confirm").disabled = mustResume;
    label("#preserved", plan.keep);
    label("#reworked", plan.change);
    label("#confirm", plan.action);
    link("#pending-proof", plan.receipt, "查看只读预览证据");
  }
}

function startPlan(kind) {
  if ((kind === "undo") !== (current === "applied") || pending !== null) return;
  pending = kind;
  draw();
  q("#pending-title").focus();
  say("只打开预览，尚未改变演练方向。");
}

function cancel() {
  if (pending === null) return;
  const old = pending;
  pending = null;
  draw();
  q(old === "undo" ? "#undo" : "#preview").focus();
  say("已取消预览，原方向与回执均未变。");
}

q("#scripts-only").hidden = false;
q("#handoff").addEventListener("click", () => {
  if (current !== "initial" || pending !== null) return;
  current = "restored";
  draw();
  q("#scope-title").focus();
  say("已查看接力核验回执。未知的材料仍需核对。");
});
q("#preview").addEventListener("click", () => startPlan("change"));
q("#undo").addEventListener("click", () => startPlan("undo"));
q("#cancel").addEventListener("click", cancel);
q("#pending-box").addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    event.preventDefault();
    cancel();
  }
});
q("#confirm").addEventListener("click", () => {
  if (pending === null || (pending === "change" && current === "initial")) return;
  current = pending === "undo" ? "undone" : "applied";
  pending = null;
  draw();
  q("#scope-title").focus();
  say(current === "applied"
      ? "演练已切换到学生版；原路径仍可查看。没有写入本地真实账。"
      : "演练已回到旧方向；学生版路径仍在。没有写入本地真实账。");
});
q("#reset").addEventListener("click", () => {
  current = "initial";
  pending = null;
  draw();
  q("#scope-title").focus();
  say("演练已回到初始画面，未更改真实文件。");
});

draw();
