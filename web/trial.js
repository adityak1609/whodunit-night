"use strict";

let finalChoice = null, revealCheck = 0;
const modeNames = {detective:"Detective",deception:"Deception"};
function modeOptions() {
  const secret = state.mode === "deception";
  return `<section class="modes" aria-label="Game mode">
    ${host() ? `<div>${Object.entries(modeNames).map(([id,label]) =>
      button("mode", label, "", `data-mode="${id}" aria-pressed="${id===state.mode}"`)).join("")}</div>` :
      `<strong>${modeNames[state.mode]} mode</strong>`}
    <small>${secret ? "The murderer knows, can bluff and may send one anonymous tip. Catch them with the most votes. A tie lets them escape." :
      "Solve it together. Even the murderer learns the truth at the reveal."}</small>
  </section>`;
}

function allegiance() {
  if (state.mode !== "deception") return "";
  return state.bluff ?
    `<section class="directive villain"><strong>You killed Vale.</strong>
      <p>Bluff on the call. You escape unless you alone get the most votes. The evidence is fixed. Once, draw attention to a published clue, even your own.</p>
      ${state.tip ? "<b>Tip delivered</b>" : state.phase==="play" ? button("tip-menu","Send anonymous tip","btn ink wide") : ""}
    </section>` :
    `<section class="directive"><strong>You’re innocent.</strong><p>One guest knows they did it. They can bluff and highlight one real clue anonymously. Catch them with a unique lead in the final vote.</p></section>`;
}

function caseFile(){
  dialog("file",esc(state.role),`${allegiance()}<p>${esc(state.secret)}</p><p><strong>Your mission</strong><br>${esc(state.mission)}</p>`,"Private · Only you");
}

function reference(index, suspect){
  const act = state.acts[index];
  return `<b>${esc(state.suspects[suspect].role)}</b> · ${esc(act.unit)} · ${act.facts[suspect].map(esc).join(" or ")}`;
}
function tipMenu() {
  const act = state.acts.at(-1);
  const records = Object.keys(act.facts);
  dialog("tip-menu","Divert suspicion",`<p>${records.length ? "Choose one published record to put in front of everyone. Your name stays hidden. You can do this once." :
    "Wait for someone to share a record. You can highlight one record during any act."}</p>
    <div class="citations">${records.map(i=>button("tip",reference(state.round,i),"",`data-seat="${i}"`)).join("")}</div>`, "Private · One anonymous tip");
}
function tipBanner() {
  return !state.tip || state.tip.index !== state.round ? "" :
    `<aside class="tip"><div class="kicker">Anonymous tip</div>
    Look again at ${reference(state.tip.index,state.tip.suspect)}. What could it mean?</aside>`;
}
function focusLine(act) {
  const role = i => state.suspects[i].role;
  const first = role(act.guest);
  const other = act.partner !== undefined ? role(act.partner) : null;
  const you = [first,other].includes(state.role);
  return `<div class="prompt ${you?"live":""}"><strong>${you?"Your turn on the call":"On the call"} · ${esc(first)}</strong><br>${esc(act.prompt)}
    ${other ? `<br><strong>${esc(other)}</strong>, challenge that story with one question.` : ""}</div>`;
}
function pollIntro(){
  return `<div class="kicker flourish">Act ${roundNames[state.round]} · Private prediction</div>
    <h2>Who do you suspect?</h2>
    <p>${state.responses} of ${actors().length} sealed · Only the totals will be revealed.</p>
    <progress value="${state.responses}" max="${actors().length}"></progress>`;
}
function predictions(){
  const sent = state.prediction !== undefined;
  return `${stageLine()}<section class="tribunal poll">
    ${pollIntro()}${tipBanner()}
    ${sent ? `<article class="panel"><h3>${state.prediction === -1 ? "You passed" : esc(state.suspects[state.prediction].role)}</h3>
      <p>Your prediction is sealed. Think of a clue to challenge the group.</p></article>` :
      `<div class="candidates">${state.suspects.map((s,i)=>
       button("predict", `<span>${esc(s.role)}<small>${esc(s.job)}</small></span>${icon("arrow")}`,"",`data-seat="${i}"`)).join("")}</div>
       ${button("predict","Pass this round","link", 'data-seat="-1"')}`}
    ${board()}</section>`;
}
function ranking(poll) {
  if (!poll.count) return "<p>Everyone passed this round.</p>";
  return `<div class="ranks">${state.suspects.map((s,i)=>i).filter(i=>poll.tally[i])
    .sort((a,b)=>poll.tally[b]-poll.tally[a])
    .map(i=>`<div><strong>${esc(state.suspects[i].role)}</strong>
     <meter aria-label="Votes for ${esc(state.suspects[i].role)}" value="${poll.tally[i]}" min="0" max="${poll.count}"></meter>
     <span>${poll.tally[i]} · ${Math.round(100*poll.tally[i]/poll.count)}%</span></div>`).join("")}</div>`;
}
function pulseText(poll) {
  if (!poll.count) return "No lead yet";
  const lead = poll.leaders[0], count = poll.tally[lead];
  const equal = poll.tally.filter(n=>n===count).length;
  return equal > 1 ? `${equal} tied for the lead` : `${esc(state.suspects[lead].role)} leads with ${count}`;
}
function floorPanel(publicScreen=false) {
  const {leaders} = state.polls.at(-1);
  const speaker = state.suspects[leaders[state.floor]];
  const inChair = speaker && speaker.role === state.role;
  const latest = state.challenges.at(-1);
  return `<div class="kicker">${icon("time")} ${inChair?"Your defence":"On the stand"} <span id="floor-time"></span></div>
    <h3>${speaker ? esc(speaker.role) : "Open discussion"}</h3>
    <p>${inChair ? "Give your alibi on the call." : "Let the character answer or have a friend defend them."}</p>
    ${!publicScreen && host() && leaders.length ? `<div class="defend">${leaders.map((i,j)=>
      button("floor", `${icon("time")} ${esc(state.suspects[i].role)} · 20s`,"btn secondary",`data-seat="${j}"`)).join("")}</div>` : ""}
    ${latest!==undefined ? `<aside class="tip"><div class="kicker">Challenge ${state.challenges.length}</div>How does ${reference(state.round,latest)} fit that story?</aside>` : ""}
    ${!publicScreen ? button("challenge-menu",state.challenged ? "Challenge sent" : "Challenge with a clue","link", state.challenged ? "disabled":"") : ""}`;
}
function debate(publicScreen=false){
  const poll=state.polls.at(-1);
  return `${publicScreen ? "" : stageLine()}<section class="tribunal">
    <div class="kicker flourish">${state.round===1?"The Midnight Trial":"Cross-examination"} · ${poll.count} predictions</div>
    <h2>${pulseText(poll)}</h2>
    <div class="debate-grid">
      <article class="panel"><div class="kicker">Suspicion · Act ${roundNames[state.round]}</div>
        ${ranking(poll)}
        <blockquote>${esc(state.instruction)}</blockquote>
        <small>${esc(state.caller)} · ${state.demo?"Includes simulated guests":"Anonymous poll"}</small>
      </article>
      <article class="panel chair">${floorPanel(publicScreen)}</article>
    </div>
    ${rumours()}${publicScreen ? "" : `${reactions()}<div class="advance">${button("file","My private file","link")}${powerButton()}
      ${host() ? button("continue", (state.round===1?"Unseal the last evidence":"Begin Act II")+icon("arrow"),"btn primary") :
      "<small>Waiting for the host to continue</small>"}</div>
      ${board()}`}</section>`;
}
function challengeMenu() {
  dialog("challenge-menu","Challenge the alibi",`<p>Put one record on screen. Ask the speaker how it fits their story.</p>
    <div class="citations">${state.suspects.map((s,i)=>button("challenge",reference(state.round,i),"",`data-seat="${i}"`)).join("")}</div>`,
    "One challenge per debate");
}
function finalTest(){
  const act = state.acts.at(-1);
  const choice = state.myFinal || finalChoice;
  return `<article class="panel last-test">
    <div class="kicker">${icon("lock")} Private deduction · ${esc(act.title)}</div>
    <div class="pair">${act.links.map(({title,text})=>`<article><strong>${esc(title)}</strong><p>${esc(text)}</p></article>`).join("")}</div>
    <p>${esc(act.trace)}</p>${listenNotes(act)}<strong>${esc(act.question)}</strong>
    <div class="choices">${act.choices.map(value=>button("theory",esc(value),"btn secondary",`data-value="${esc(value)}" aria-pressed="${choice===value}" ${me().voted?"disabled":""}`)).join("")}</div>
    <small>${choice ? "Your selection appears on your board. It won’t be checked until the reveal." : "Choose privately, then use your board to accuse a guest."}</small></article>`;
}
function trend(){
  const series = [...state.polls, state.verdict];
  const scores = i=>series.map(s=>s.tally[i]);
  return `<section class="panel trend"><div class="kicker">The vote by act</div><h3>How suspicion shifted</h3>
    <div><span>Suspect</span><span>I</span><span>II</span><span>Final</span></div>
    ${state.suspects.map((s,i)=>({i,role:s.role,n:scores(i)})).filter(s=>s.n.some(Boolean)||s.i===state.verdict.culprit)
    .sort((a,b)=>b.n[2]-a.n[2] || b.n[1]-a.n[1]).map(({i,role,n})=>
      `<div class="${state.verdict.culprit===i?"actual":""}"><strong>${esc(role)}</strong>${n.map(v=>`<span>${v}</span>`).join("")}</div>`).join("")}
    <small>Votes per suspect · Passes excluded${state.demo?" · Includes simulated votes":""}</small></section>`;
}
function curtain(publicScreen=false){
  return `<section class="tribunal curtain">
    <div class="kicker flourish">The Midnight Trial · Ballots sealed</div>
    <h2>One of you did it.</h2>
    <div class="seal"><span id="reveal-time"></span></div>
    <p>The truth is about to come out.</p>
    ${!publicScreen && host() ? button("reveal","Reveal now","btn secondary"):""}
    </section>`;
}
function trialTicker(){
  const floor=$("#floor-time"), reveal=$("#reveal-time");
  if (floor && state.until) {
    const seconds = Math.ceil(state.until-hotelNow());
    floor.textContent = seconds>0 ? seconds+"s" : "Time’s up";
  }
  if (reveal){
    const left = Math.max(0, Math.ceil(state.revealAt-hotelNow()));
    reveal.textContent = left>59 ? Math.floor(left/60)+":"+String(left%60).padStart(2,"0") : String(left);
    if (!left && Date.now()-revealCheck>1200) {
      revealCheck = Date.now();
      if (socket?.readyState===WebSocket.OPEN) move("ping");
    }
  }
}
setInterval(trialTicker,250);
