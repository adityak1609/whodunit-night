"use strict";

const staff = {
  signal: ["Ida","Engineer","What was the starting light?","How many pulses?"],
  chime: ["Louis","Pianist","What was the first note?","How many changes?"],
  cargo: ["Emil","Baggage porter","How heavy was the loaded trunk?","What was its empty weight?"],
  tread: ["June","Ski guide","What is the toe shape?","How many studs?"],
  wax: ["Sana","Chandler","Which base pigment?","What was on the wick?"],
  lift: ["Ed","Lift operator","Which passes at the summit?","Which passes at the valley?"],
  photo: ["Alma", "Night porter", "Are the camera clocks accurate?", "When did Vale die?"],
  mask: ["Ren", "Mask maker", "What did the mirror show?", "How was the rack arranged?"],
  key: ["Sol", "Locksmith", "Which door was locked?", "What does the lock register say?"]
};

let conversation = [], pendingQuestion = null, talkIndex = 0, standby = null;
let omitted = new Set(), nominations = {};

function clearInvestigation() {
  conversation = []; pendingQuestion = null; standby = null;
  omitted.clear(); nominations = {};
}
function evidenceIcon(key) {
  const path = {
    photo: '<path d="M2 7h5l2-3h6l2 3h5v13H2z"/><circle cx="12" cy="13" r="4"/>',
    mask: '<path d="M2 6q5-2 10 2 5-4 10-2 0 9-5 11-3 1-5-2-2 3-5 2Q2 15 2 6Z"/><path d="m6 10 3 2m9-2-3 2"/>',
    key: symbols.key
  }[key];
  return `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${path||symbols.book}</svg>`;
}
function exhibit(card) {
  const act = state.acts.at(-1), subject = state.suspects[card.suspect].role;
  if (card.archive) return `<p>${esc(card.text)}</p>`;
  const value=card.values[0];
  if (act.key==="photo") {
    const [location, time]=value.split(" ");
    return `<figure class="photograph"><div class="camera ${location==="Garden"?"garden":"lobby-photo"}">
      <span>${esc(location)} · ${esc(time)}</span></div>
      <figcaption>Identified as ${esc(subject)}</figcaption></figure>`;
  }
  return `<div class="slip ${act.key}"><b>${esc(state.place.name)} · 31 Dec</b>
      <div><span>Issued to</span><strong>${esc(subject)}</strong></div>
      <div><span>${esc(act.unit)}</span><strong>${esc(value)}</strong></div></div>`;
}
function clockLock(card) {
  const {name, field, choices} = card.sync;
  return `<div class="clock-lock">
    <strong>${icon("time")} Two-phone clock</strong>
    <p>Read your record to <b>${esc(name)}</b>. Ask for their ${esc(field)}. Tap it to share your clue.</p>
    <div>${choices.map(value=>button("share", esc(value), "btn ink", `data-seat="${card.suspect}" data-setting="${esc(value)}"`)).join("")}</div>
    <small>Both records open when the two clocks agree.</small></div>`;
}
function deduction(act) {
  const available = act.links.every(Boolean);
  return `<section class="panel deduction">
    <div class="row"><h3>Connect the records</h3><small>${act.links.filter(Boolean).length} / 2</small></div>
    ${listenNotes(act)}
    <div class="pair">${act.links.map((record, i) => record ?
      `<article><strong>${esc(record.title)}</strong><p>${esc(record.text)}</p></article>` :
      `<article class="missing">${icon("lock")}Record ${i+1} is still sealed</article>`).join("")}</div>
    ${act.target ? `<div class="matched">${icon("check")}<span>${esc(act.explanation)}</span></div>` :
      state.round===2 ? `<p>Make your final deduction privately on the ballot. The answer stays sealed until the reveal.</p>` :
      available ? `<strong>${esc(act.question)}</strong>
        <div class="choices">${act.choices.map(v => button("deduce", esc(v), "btn secondary", `data-value="${esc(v)}"`)).join("")}</div>
        <small>Discuss it on the call. Anyone can answer for the group.</small>` :
        `<small>${act.clockReady !== undefined ? `Two-phone clock · ${act.clockReady} of 2 settings confirmed. Read the records to each other on the call.` : "Share your cards to uncover both halves of this deduction."}</small>`}
    <div class="control"><div><strong>${Object.keys(act.facts).length} / ${state.players.length} observations</strong>
      <small>${progressText(act)}</small></div>
      ${host() ? button("next", (state.round === 2 ? "Open voting" : "Open secret poll") + icon("arrow"), "btn primary",
        (act.target || state.round === 2) && Object.keys(act.facts).length === state.players.length ? "" : "disabled") : ""}
    </div>
  </section>`;
}
function progressText(act) {
  if (Object.keys(act.facts).length === state.players.length) {
    if (!act.target && state.round!==2) return "Link the two records to continue.";
    return host() ? "Ready when the group is." : "Waiting for the host.";
  }
  if (state.demo && !Object.keys(act.facts).length) return "Simulated guests share after you.";
  return "Waiting for " + actors().filter(p => p.pending && !p.bot).map(p => esc(p.name)).join(", ");
}

function interview(index = state.round, substitute = null) {
  talkIndex = index; standby = substitute;
  const act = state.acts[index], [name, role, a, b] = staff[act.key];
  const who = state.players[substitute];
  const person = who?.introduced ? state.suspects[who.introduced - 1] : null;
  const title = who ? (person?.role || (state.venue==="hotel"?"Hotel archivist":"Archivist")) : name;
  const history = conversation.filter(m => m.index === index && m.standin === substitute);
  const busy = Boolean(pendingQuestion);
  dialog("interview", esc(title), `<div class="witness-sub">${who ? "Understudy · " + esc(person?.job || "Public archive") : role} · ${esc(act.title)}</div>
    <div class="tabs">${state.acts.map((v, i) => button("staff", staff[v.key][0], i === index && !who ? "active" : "", `data-seat="${i}"`)).join("")}
    ${state.players.map((p, i) => p.away ? button("standin", esc(p.introduced ? state.suspects[p.introduced-1].role : "Archivist"), i === substitute ? "active" : "", `data-seat="${i}"`) : "").join("")}</div>
    <div class="thread" role="log">
    <p>${who ? "I’m covering an empty seat. I can discuss this act’s public evidence. The guest’s private file stays sealed." :
      "I can discuss what’s been shared this act. Ask about a guest by name, or ask for a hint."}</p>
    ${history.map(m => `<p class="asked">${esc(m.question)}</p><p>${esc(m.text)}<small>${esc(m.mode)}</small></p>`).join("")}
    ${busy ? `<p class="asked">${esc(pendingQuestion)}</p><small>Checking the records…</small>` : ""}
    </div>
    <div class="suggestions">${[a,b,"Give me a hint",...(history.length?["Tell me more"]:[]),...(state.map.some(m=>m.title===act.title)?["What did the archive reveal?"]:[])].map(msg =>
      button("suggest", esc(msg), "", `data-value="${esc(msg)}" ${busy ? "disabled" : ""}`)).join("")}</div>
    <form id="interview-form"><input name="question" aria-label="Ask a question" required maxlength="180" placeholder="Ask about the evidence…" ${busy ? "disabled" : ""}>
      <button class="btn primary" aria-label="Send question" ${busy ? "disabled" : ""}>${icon("send")}</button></form>
    <small>Private to you · ${24 - state.interviews} questions left. ${window.CLOUD_WITNESS ? "Questions go to Bedrock. Keep personal details out." : "Local witness script."}</small>`, "Witness interview");
  const log = modal.querySelector(".thread");
  log.scrollTop = log.scrollHeight;
}
function ask(question) {
  if (!question.trim() || pendingQuestion || sending || socket?.readyState !== WebSocket.OPEN) return;
  pendingQuestion = question.trim();
  const previous=conversation.filter(m=>m.index===talkIndex&&m.standin===standby).at(-1)?.refs;
  move("ask", {question: pendingQuestion,index:talkIndex,standin:standby,previous});
  interview(talkIndex, standby);
}
function answered(data) {
  if (!pendingQuestion || data.code !== session?.code) return;
  conversation.push({...data.reply, question: pendingQuestion});
  state.interviews = data.remaining !== undefined ? 24 - data.remaining : state.interviews + 1;
  pendingQuestion = null;
  if (panel === "interview" && modal.open) interview(talkIndex, standby);
}
function honoursBallot() {
  if (me().voted || actors().length < 2) return "";
  return `<details class="panel honours"><summary>Nominate your friends <small>Optional · Sealed with your ballot</small></summary>
    ${state.awards.map((name,j) => `<label>${esc(name)}<select data-award="${j}">
      <option value="">Skip this award</option>
      ${state.players.map((p,i) => !p.away && i !== state.me ?
        `<option value="${i}" ${nominations[name] === i ? "selected" : ""}>${esc(p.name)}</option>` : "").join("")}
    </select></label>`).join("")}</details>`;
}
function certificates() {
  return `<section class="panel trophies"><div class="kicker">Curtain call</div><h3>Table awards</h3>
    ${state.honours.map(a => `<div><strong>${esc(a.title)}</strong><span>${a.winners.map(i => esc(state.players[i].name)).join(", ") || "No correct ballots"}</span></div>`).join("")}
    </section>`;
}

// These exclusions are calculated by the server's solver only after voting.
// A removed linking document invalidates its entire chain. A removed
// observation restores just that guest's eligibility for this chain.
function replay() {
  const remaining = new Set(state.suspects.map((_,i) => i));
  const rows = state.acts.map((act, i) => {
    const valid = act.links.every((_,j) => !omitted.has(`${i}L${j}`));
    const before = remaining.size;
    if (valid) for (const id of act.excluded) if (!omitted.has(`${i}F${id}`)) remaining.delete(id);
    const switches = [...act.links.map((l,j) => [`${i}L${j}`,l.title]),
                        ...state.suspects.map((s,j) => [`${i}F${j}`,s.role + " · " + act.facts[j].join(" / ")])];
    return `<details class="link-test" data-index="${i}"><summary>
      <span>${evidenceIcon(act.key)}${esc(act.title)}</span><strong>${before} → ${remaining.size}</strong></summary>
      <p>${valid ? esc(act.explanation) : "One or both records are missing. This deduction can’t rule anybody out."}</p>
      <div class="switches">${switches.map(([id,label]) =>
        `<label><input type="checkbox" data-proof="${id}" ${omitted.has(id) ? "" : "checked"}>${esc(label)}</label>`).join("")}</div>
    </details>`;
  }).join("");
  return `<section class="panel replay"><div class="row"><h3>Replay the evidence</h3>
     ${button("all-clues","Restore all","link")}</div>
     <p>Open any act and remove a record or observation. Watch who comes back into the case.</p>
     ${rows}<div class="survivors" aria-live="polite"><strong>${remaining.size} possible ${remaining.size===1 ? "culprit" : "culprits"}</strong>
      <p>${[...remaining].map(i=>esc(state.suspects[i].role)).join(" · ")}</p></div></section>`;
}
function refreshReplay(id) {
  const open = [...document.querySelectorAll(".link-test[open]")].map(el => el.dataset.index);
  $(".replay").outerHTML = replay();
  for (const i of open) $(`.link-test[data-index="${i}"]`).open = true;
  if (id) $(`[data-proof="${id}"]`).focus({preventScroll:true});
}

document.addEventListener("change", event => {
  const el = event.target;
  if (el.dataset.award !== undefined) {
    const title = state.awards[Number(el.dataset.award)];
    if (el.value === "") delete nominations[title];
    else nominations[title] = Number(el.value);
  }
  if (el.dataset.proof) {
    if (el.checked) omitted.delete(el.dataset.proof); else omitted.add(el.dataset.proof);
    refreshReplay(el.dataset.proof);
  }
});
