"use strict";
const $ = selector => document.querySelector(selector);
const main = $("#main"), nav = $("#nav"), modal = $("#modal");
const symbols = {
  book: '<path d="M12 6C9 4 5 4 2 5v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1v14"/>',
  sound: '<path d="M3 9h4l5-5v16l-5-5H3zM16 8q4 4 0 8m3-11q7 7 0 14"/>',
  mute: '<path d="M3 9h4l5-5v16l-5-5H3zM16 9l6 6m-6 0 6-6"/>',
  people: '<circle cx="9" cy="8" r="3.5"/><path d="M2 20v-1a7 6 0 0 1 14 0v1M16 5a3.5 3.5 0 0 1 0 7m2 3q4 1 4 5"/>',
  time: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
  phone: '<rect x="5" y="2" width="14" height="20" rx="3"/><path d="M11 18h2"/>',
  key: '<circle cx="16" cy="8" r="5.5"/><path d="M12 12 2 22m3-3 3 3m0-6 2 2M17 7h.1"/>',
  enter: '<path d="M12 3h7v18h-7M2 12h13m-5-5 5 5-5 5"/>',
  play: '<circle cx="12" cy="12" r="9.5"/><path d="m10 8 6 4-6 4z" fill="currentColor" stroke-width="1"/>',
  close: '<path d="M5 5l14 14M5 19 19 5"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M4 16H3V3h13v1"/>',
  arrow: '<path d="M3 12h18m-7-7 7 7-7 7"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 1 1 8 0v3M12 15v2"/>',
  done: '<path d="m4 13 5 5L20 6"/>',
  send: '<path d="m3 9 18-6-6 18-4-8zM11 13 21 3"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  back: '<path d="M21 12H3m7-7-7 7 7 7"/>',
  star: '<path d="m12 1 2.3 8.7L23 12l-8.7 2.3L12 23l-2.3-8.7L1 12l8.7-2.3z" fill="currentColor" stroke="none"/>',
};
const icon = name => `<svg aria-hidden="true" class="icon" viewBox="0 0 24 24">${symbols[name]}</svg>`;
const escapeHTML = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const esc = escapeHTML;
const button = (action, label, style = "", extra = "") =>
  `<button type="button" class="${style}" data-action="${action}" ${extra}>${label}</button>`;
const closeButton = button("close", icon("close"), "close", 'aria-label="Close"');
const actors = () => state.players.filter(p => !p.away);
const host = () => state.host === state.me;
const me = () => state.players[state.me];
const storageKey = presenting ? "whodunit.display."+screenCode : "whodunit.v2";
const invited = new URL(location.href).searchParams.get("room")?.slice(0, 6).toUpperCase();
let state = null, session = presenting ? audienceSession(storageKey) : JSON.parse(sessionStorage.getItem(storageKey) || "null");
let socket, retry, toastTimer, sending, sendTimer, panel, audio, sound = false;
let marks = new Set(), selection = null, showSecret = false;
if (!presenting && invited && invited !== session?.code) session = null;

function notify(message, duration = 3600) {
  const toast = $("#toast");
  clearTimeout(toastTimer);
  toast.textContent = message;
  toast.classList.toggle("visible", Boolean(message));
  toastTimer = setTimeout(() => toast.classList.remove("visible"), duration);
}

function navigation() {
  if (presenting) return displayNav();
  nav.innerHTML = (state ? button("guests", icon("people") + `Guests (${actors().length})`) : "") +
    button("how", icon("book") + '<span>How to play</span>', "help", 'aria-label="How to play"') +
    '<i class="divider"></i>' + button("sound", icon(sound ? "sound" : "mute") +
      `<span>Sound ${sound ? "on" : "off"}</span>`, "sound", `aria-label="Sound ${sound ? "on" : "off"}" aria-pressed="${sound}"`) +
    (state ? button("leave", icon("enter"), "exit", 'aria-label="Leave game" title="Leave game"') : "");
}
function home() {
  document.body.className = "home";
  navigation();
  main.innerHTML = `<section class="hero">
    <div class="kicker flourish">New Year’s Eve mystery</div>
    <h1>Whodunit<br><em>Night</em><span class="spark">${icon("star")}${icon("star")}${icon("star")}</span></h1>
    <p>A midnight mystery. A secret on every phone.<br>Solve the case with friends, wherever you are.</p>
    <div class="actions">
      ${button("host", icon("key") + "Host a game", "btn primary")}
      ${button("join", icon("enter") + "Join a game", "btn secondary")}
    </div>
    <div class="trials">${button("demo", icon("play") + "Try a solo demo", "demo")}
      ${button("bluff-demo","Play as the killer","demo alt")}${button("cases","Explore 3 cases","demo alt")}</div>
  </section>
  <div class="meta"><span>${icon("people")}4–11 players</span><b></b>
    <span>${icon("time")}15–25 min</span><b></b><span>${icon("phone")}One phone each</span></div>`;
}

function dialog(id, title, body, label = "Whodunit Night") {
  panel = id;
  modal.innerHTML = `${closeButton}<div class="kicker">${label}</div>
    <h2 id="modal-title">${title}</h2>${body}<p role="alert" id="error"></p>`;
  if (!modal.open) modal.showModal();
  modal.querySelector("input")?.focus();
}

function showEntry(join) {
  dialog(join ? "join" : "host", join ? "Join a game" : "Host a game",
    `<p>${join ? "Ask your host for the room code." : "Get a room code to share with your friends."}</p>
    <form id="entry">
      ${join ? `<label>Room code<input name="code" autocomplete="off" spellcheck="false" required minlength="6" maxlength="6" placeholder="6 characters" value="${esc(invited || "")}"></label>` : ""}
      <label>Your name<input name="name" required autocomplete="given-name" maxlength="20" placeholder="e.g. Alex"></label>
      <label>City <small>Optional</small><input name="city" maxlength="24" placeholder="e.g. Mumbai"></label>
      <button class="btn primary wide" type="submit">${join ? "Join room" : "Create room"} ${icon("arrow")}</button>
    </form>`);
  if (invited && join) modal.querySelector('[name="name"]').focus();
}
function how() {
  dialog("how", "How to play", `<ol class="instructions">
    <li><strong>Get everyone on a call.</strong> Use your usual voice or video app. Share the room code with 4–11 players, including the host. Keep your own screen private.</li>
    <li><strong>Choose a mode.</strong> In Detective the culprit is a surprise for everyone. In Deception one guest knows, may bluff and can send one tip using real evidence. Read your private file.</li>
    <li><strong>Share and deduce.</strong> Read your observation aloud. Two guests hold the records. For the cameras, each sets the other guest’s clock information. Interview staff for hints.</li>
    <li><strong>Test your suspicions.</strong> After each of the first two acts, privately predict or pass. Defend a suspect on the call and challenge a story with a clue.</li>
    <li><strong>Search the map.</strong> Tap a room and solve its lock to earn a charge. Your private ability helps you investigate. Offering a pact risks a public rumour, which never proves guilt.</li>
    <li><strong>Rule out suspects.</strong> Match the three records. Only the hotel camera works in reverse. A photo taken at the moment of the attack clears a guest.</li>
    <li><strong>Vote and celebrate.</strong> Make the final deduction privately and accuse someone. Even an absent character can be guilty. In Deception, the killer escapes unless they alone get the most votes. Replay the evidence and share a toast.</li>
    </ol>${button("close", "Got it", "btn primary wide")}`, "The house rules");
}

function guestList(manage = false) {
  const lobby = state.phase === "lobby";
  return state.players.map((p, i) => {
    let status = p.away ? "Away" : i === state.host ? "Host" : p.bot ? "Simulated" : "Joined";
    if (!p.away && state.phase === "vote") status = p.voted ? "Voted" : "Voting";
    if (!p.away && state.phase === "play" && !p.bot) status = p.pending ? "To share" : "Shared";
    if (!p.away && p.presence !== "here") status = p.presence === "absent" ? "Offline" : "Rejoining";
    const display = p.introduced ? state.suspects[p.introduced-1].role : p.city;
    const canRemove = manage && host() && !["end","curtain"].includes(state.phase) && i !== state.me && !p.away;
    return `<li><span class="initial">${esc(Array.from(p.name)[0].toUpperCase())}</span><div>
      <strong>${esc(p.name)}${i === state.me ? " (you)" : ""}</strong><small>${esc(display || "Guest")}</small></div>
      <small class="status">${status}</small>
      ${canRemove ? button("confirm-cover", lobby ? "Remove" : "Cover seat", "link", `data-seat="${i}"`) : ""}</li>`;
  }).join("");
}
function guests() {
  const scroll = modal.scrollTop;
  dialog("guests", "Guest list", `<p>${state.demo ? "Solo demo with nine simulated guests." :
    state.phase === "lobby" ? "Share the code before you begin." : "A missing heartbeat shows as Rejoining. After 75 seconds, the guest shows as Offline. Only cover a seat if they’ve left for good."}</p>
    <ul class="list">${guestList(true)}</ul>
    ${host() ? button("display","Shared screen","btn secondary wide") : ""}
    ${!host() && state.canTakeOver ? button("takeover", "Take over as host", "btn secondary wide") : ""}
    ${button("leave", "Leave game", "link leave")}`,
    state.demo ? "Solo demo" : "Room " + esc(state.code));
  modal.scrollTop = scroll;
}
function lobby() {
  const count = state.players.length;
  return `${clockMarkup()}<div class="lobby-grid"><section class="panel invite">
    <div class="kicker flourish">${esc(state.place.name)}</div>
    <h2>Gather your guests</h2>
    <p>Get everyone on a call and share this room code. Each guest needs their own screen.</p>
    <div class="room-code">${esc(state.code)}</div>
    ${button("copy", icon("copy") + "Copy invite link", "btn secondary")}
    ${lobbyCases()}
    ${modeOptions()}
    ${host() ? button("display","Open shared screen","link wide display-option") : ""}
    ${host() ? button("clock",icon("time")+(state.deadline ? "Adjust countdown" : "Add a New Year’s countdown"),"link wide clock-button") : ""}
    <div class="start">${host() ? button("start", "Start the mystery " + icon("arrow"), "btn primary wide", count < 4 ? "disabled" : "") : ""}
    <small>${count < 4 ? `Waiting for ${4 - count} more to start` : host() ? "Starting locks the guest list." : "Waiting for the host to start…"}</small></div>
    </section><section class="panel"><div class="row"><h3>Guest list</h3><span class="number">${count} / 11</span></div>
    <ul class="list">${guestList(true)}</ul></section></div>`;
}

const roundNames = ["I", "II", "III"];
function stageLine() {
  return `${clockMarkup()}<div class="stage"><span>${state.demo ? "Solo demo" : "Room " + esc(state.code)}</span>
    <span>${icon("star")} ${modeNames[state.mode]} · ${esc(state.director)}</span>
    ${button("proof", icon("check") + "One solution", "link")}
    ${host() ? button("display","Shared screen","link") : ""}
    ${state.demo && state.phase === "play" && !state.players.some(p => p.away) ?
      button("simulate", "Simulate a dropout", "simulate") : ""}
    </div>${state.canTakeOver && !host() ? button("takeover","Host offline · Take over","btn secondary") : ""}`;
}
function file() {
  const p = state;
  return `<aside class="dossier">
    <div class="kicker">${icon("lock")} Private · Only you</div>
    <h3>${esc(p.role)}</h3>
    <div class="occupation">The ${esc(p.job.toLowerCase())}</div>
    <div>${powerButton()}</div>
    ${button("secret", showSecret ? "Close private file" : state.mode==="deception" ? "Check allegiance & secret" : "Read secret & mission", "link")}
    ${showSecret ? `${allegiance()}<p class="secret">${esc(state.secret)}</p>
      <strong>Secret mission</strong><p class="secret">${esc(state.mission)}</p>
      ${button("mission", state.completed ? "✓ Mission completed · Undo" : "Mark mission complete", "link wide")}
      ${me().introduced ? "<small>You introduced yourself to the table.</small>" : button("intro","Introduce my role to everyone","link wide")}` : ""}
    <hr>
    ${state.private.map(card => `<div class="clue">
      <div class="kicker">${evidenceIcon(state.acts.at(-1).key)}${card.archive ? "Reissued · Hotel archive" : esc(card.artifact)}</div>
      ${exhibit(card)}
      ${card.link ? `<div class="enclosure"><strong>${esc(card.link.title)}</strong>${esc(card.link.text)}</div>` : ""}
      ${card.sync ? clockLock(card) : button("share", icon("send") + (card.archive ? "Share archive fact" : "Share clue"), "btn ink wide", `data-seat="${card.suspect}"`)}
    </div>`).join("") || `<div class="shared">${icon("check")} All your clues are shared.</div>`}
    <small>${state.private.length ? "Read it aloud. Sharing publishes the observation and any attached record." : "Use the records to make a deduction."}</small>
  </aside>`;
}

function board() {
  const ballot = state.phase === "vote", ended = state.phase === "end";
  const table = state.acts.concat(Array(3 - state.acts.length).fill(null));
  const rows = state.suspects.map((p, i) => {
    const cls = [marks.has(i) && !ended ? "crossed" : "", ballot && i === selection ? "chosen" : "",
                 ended && i === state.verdict.culprit ? "guilty" : ""].join(" ");
    const action = ballot ? "select" : "mark";
    return `<tr class="${cls}" ${ended ? "" : `data-action="${action}" data-seat="${i}"`}>
     <td><button class="person" type="button" ${ended || (ballot && me().voted) ? "disabled" :
       `aria-pressed="${ballot ? i === selection : marks.has(i)}"`}>
       <strong>${esc(p.role)}${ballot && selection === i ? " ✓" : ""}</strong>
       <small>${esc(p.job)}</small></button></td>
       ${table.map(act => {
         const options = act?.facts[i];
         return `<td>${options ? options.map(esc).join(" / ") : "–"}</td>`;
       }).join("")}
       ${ended ? `<td>${state.verdict.tally[i]}</td>` : ""}</tr>`;
  }).join("");
  return `<section class="panel board">
    <div class="row"><h3>${ballot ? "Your ballot" : "Evidence board"}</h3>
    ${!ballot && !ended ? button("reset", "Clear marks", "link") : ""}</div>
    <p>${ended ? "Final observations and ballots." : ballot ?
      "Select a suspect. Even an absent guest can be guilty." :
      "Tap a name to cross it off privately. A slash means either option is possible."}</p>
    ${state.acts.some(a=>a.key==="photo" && a.target) ? '<p class="board-tip">A photo at the marked time clears a guest. The killer must match the mask and key.</p>' : ""}
    <table><thead><tr><th>Suspect</th>${table.map((act,i) =>
      `<th>${act ? esc(act.unit) : "Act " + roundNames[i]}</th>`).join("")}${ended ? "<th>Votes</th>" : ""}</tr></thead>
      <tbody><tr class="target"><td>Test</td>${table.map(act =>
        `<td>${act?.target || (ballot && finalChoice) ? (act.key==="photo" ? "≠ " : "") + esc(act.target || finalChoice) + (act.target ? "" : " ?") : icon("lock")}</td>`).join("")}${ended ? "<td></td>" : ""}</tr>${rows}</tbody>
    </table>
  </section>`;
}

function play() {
  const act = state.acts.at(-1);
  const dropped = state.players.filter(p => p.away);
  const offline = actors().some(p => p.presence === "absent");
  return `${stageLine()}
    ${host() && offline ? button("guests","Guest offline · Review seats","link") : ""}
    ${dropped.length ? `<div class="notice">${icon("check")}<div>${dropped.map(p => esc(p.name)).join(", ")} away. Unshared clues replaced privately. The solver still finds one answer.</div>${button("understudy","Ask understudy","link")}</div>` : ""}
    <div class="case-grid">
      <section class="panel story">
        <div class="kicker">Act ${roundNames[state.round]} of III · ${esc(state.place.name)}</div>
        <h2>${esc(act.title)}</h2>
        ${state.round === 0 ? `<p>${esc(state.place.intro)} One of you killed him.</p>` : ""}
        ${roomMap()}
        <blockquote>${esc(act.trace)}</blockquote>
        ${focusLine(act)}${tipBanner()}${rumours()}${reactions()}
        <div class="story-actions">${button("interview",icon("book")+"Interview "+staff[act.key][0],"btn secondary")}
          ${button("listen",icon("sound")+"Narrate","link")}</div>
      </section>
      ${file()}
      ${deduction(act)}
      ${board()}
    </div>`;
}
function vote() {
  const count = actors().filter(p => p.voted).length;
  if (me().voted) selection = state.myVote;
  if (me().voted) finalChoice = state.myFinal;
  const selected = selection === null ? "Select a suspect" : "Accuse " + esc(state.suspects[selection].role);
  return `${stageLine()}<section class="voting">
    <div class="kicker flourish">The Midnight Trial</div><h2>Whodunit?</h2>
    ${finalTest()}${tipBanner()}${honoursBallot()}${board()}<div class="control"><div><strong>${count} / ${actors().length} votes sealed</strong>
      <small>${me().voted ? "Waiting for everyone else…" : finalChoice ? "Your choice is final." : "Choose your deduction above."}</small></div>
      ${me().voted ? icon("check") : button("vote", selected, "btn primary", selection === null || !finalChoice ? "disabled" : "")}
    </div></section>`;
}
function ending() {
  const v = state.verdict;
  const guilty = state.suspects[v.culprit];
  return `${clockMarkup()}<section class="result">
      <div class="kicker flourish">${state.mode==="deception" ? (v.caught ? "The table caught the killer" : "The killer escaped") : v.yourVote === v.culprit ? "You cracked the case" : "The culprit escaped your vote"}</div>
      <h2>${esc(guilty.role)}</h2>
      <p>The ${esc(guilty.job.toLowerCase())} killed Adrian Vale.</p>
      <div class="traces">${state.acts.map(a => `<div><small>${a.key==="photo"?"Alibi time":esc(a.key)}</small>${esc(a.target)}</div>`).join("")}</div>
      <div class="panel"><h3>The motive</h3><p>From the killer’s private file</p>
      <blockquote>“${esc(v.motive)}”</blockquote>
      <p>You voted for <strong>${esc(state.suspects[v.yourVote].role)}</strong>. ${v.correct} of ${v.total} players were right${state.demo ? " (including simulated votes)" : ""}.</p></div>
      <div class="panel"><h3>Your final deduction · ${esc(v.yourFinal)}</h3><p>${v.yourFinal===state.acts[2].target ? "You got it. " : ""}${esc(state.acts[2].explanation)}</p></div>
      ${survey()}${trend()}${replay()}${certificates()}${party()}
      ${board()}
      ${button("exit", "Back to home", "btn primary")}
    </section>`;
}
function render(top = false) {
  document.body.dataset.venue=state.venue;
  if (presenting) return displayRender();
  if (["display","copy-display"].includes(panel) && !host()) modal.close();
  if (!state) return home();
  const expanded = $(".honours[open]");
  const openTests = [...document.querySelectorAll(".link-test[open]")].map(t=>t.dataset.index);
  document.body.className = "game " + state.phase;
  navigation();
  main.innerHTML = ({lobby, play, poll:predictions, debate, vote, curtain, end: ending})[state.phase]();
  trialTicker();
  if (expanded && $(".honours")) $(".honours").open = true;
  for(const i of openTests) {
    const el = $(`.link-test[data-index="${i}"]`);
    if (el) el.open = true;
  }
  ticker();
  if(state.phase==="end") drawPostcard();
  if (panel === "guests" && modal.open) guests();
  refreshSidePanel();
  if (top) window.scrollTo(0, 0);
}

function reset() {
  silence();
  clearInvestigation();
  lastMidnight = 0;
  sessionStorage.removeItem(storageKey);
  state = session = selection = null;
  finalChoice = null;
  delete document.body.dataset.venue;
  showSecret = false; marks.clear();
  if (presenting) return displayOff();
  history.replaceState(null, "", "/");
  modal.close();
  home();
  window.scrollTo(0, 0);
}
function finishSend() {
  clearTimeout(sendTimer);
  document.body.removeAttribute("aria-busy");
  sending = null;
}
function onMessage(event) {
  const data = JSON.parse(event.data);
  if (data.ack === sending || data.error || data.closed) finishSend();
  if (data.error) {
    if (presenting) return reset();
    if (pendingQuestion) {
      pendingQuestion = null;
      if (panel === "interview" && modal.open) interview(talkIndex, standby);
    }
    if (session && /seat has been closed|expired|elsewhere/i.test(data.error)) reset();
    if (modal.open) $("#error").textContent = data.error;
    else notify(data.error);
    return;
  }
  if (data.closed && data.code === session?.code) {
    reset();
    if (!presenting && data.ack !== "leave") notify("Your seat is no longer active on this device.");
    return;
  }
  if (data.reply) return answered(data);
  if (data.ack==="feedback") {modal.close();notify("Feedback saved. Thank you!");}
  if (data.ack==="withdraw") notify("Your reactions and feedback were cleared.");
  if (data.ack === "resetScreen") {modal.close(); notify("Previous display link disabled.");}
  if (["wish", "clock", "takeover", "introduce","challenge","tip"].includes(data.ack)) modal.close();
  if (!data.state) return;
  if (Boolean(data.state.audience) !== presenting) return;
  if (data.now) driftMs = data.now - Date.now();
  if (data.token) {
    session = {token: data.token, code: data.state.code};
    sessionStorage.setItem(storageKey, JSON.stringify(session));
    history.replaceState(null, "", "/");
    modal.close();
  }
  if (data.state.code !== session?.code || (state && data.state.version <= state.version)) return;
  const next = data.state;
  const changed = state?.phase !== next.phase || state?.round !== next.round;
  const redraw = changed || state.canTakeOver !== next.canTakeOver || !["ping","screenPing"].includes(data.ack) ||
    JSON.stringify({...state, version: 0}) !== JSON.stringify({...next, version: 0});
  state = next;
  if (changed) {
    modal.close();
    showSecret = false;
    notify("");
  }
  if (redraw) render(changed);
  if (changed) {
    announce();
    if (state.phase === "end") fireworks();
  }
}

function connect() {
  clearTimeout(retry);
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  socket = new WebSocket(window.SOCKET_URL || scheme + "//" + location.host + "/ws");
  socket.onopen = () => {
    if (session) move(presenting ? "watch" : "resume");
    else if (queued) {
      const [action, data] = queued;
      queued = null;
      move(action, data);
    }
  };
  socket.onmessage = onMessage;
  socket.onclose = () => {
    finishSend();
    pendingQuestion = null;
    if (panel === "interview" && modal.open) modal.close();
    if (session || queued) {
      notify("Reconnecting to the hotel…");
      retry = setTimeout(connect, 2000);
    }
  };
}
let queued;
function move(action, data = {}) {
  if (presenting) {
    if (action==="ping") action="screenPing";
    else if (action!=="watch") return;
  }
  if (sending) return;
  if (socket?.readyState !== WebSocket.OPEN) {
    if (!session) queued = [action, data];
    if (socket?.readyState !== WebSocket.CONNECTING) connect();
    return;
  }
  if (action !== "ping" && action !== "screenPing") {
    sending = action;
    document.body.setAttribute("aria-busy", "true");
    sendTimer = setTimeout(() => {
      finishSend();
      notify("No response. Reconnecting…");
      socket.close();
    }, 30000);
    if (["demo", "start"].includes(action)) notify("Checking the case and dealing clues…", 28000);
  }
  socket.send(JSON.stringify({action, ...session, ...data}));
}
setInterval(() => {
  if (session && socket?.readyState === WebSocket.OPEN && !sending) move("ping");
}, 15000);

function confirmCover(i) {
  const p = state.players[i], lobby = state.phase === "lobby";
  dialog("cover", (lobby ? "Remove " : "Cover for ") + esc(p.name) + "?",
    `<p>${lobby ? "This guest will leave the lobby." : "This permanently closes their seat. Their character stays a suspect. An understudy answers from shared records, and the archive privately replaces unshared clues. Leave the seat open if they’re reconnecting."}</p>
    <div class="actions">${button("cover", lobby ? "Remove" : "Cover seat", "btn primary", `data-seat="${i}" data-name="${esc(p.name)}"`)}
    ${button("close", "Cancel", "btn secondary")}</div>`, "Guest list");
}
function leave() {
  if (state.phase === "end") return reset();
  if (state.phase === "curtain") return notify("All ballots are sealed. The reveal is coming.");
  dialog("leave", "Leave this game?", `<p>${state.demo ? "Your solo demo will end." :
    "Your seat will close. Refresh the page instead if you just need to reconnect."}</p>
    <div class="actions">${button("exit", "Leave game", "btn primary")}${button("close", "Stay", "btn secondary")}</div>`);
}
async function copyInvite() {
  const url = location.origin + "/?room=" + state.code;
  const local = /^localhost$|^127\./.test(location.hostname);
  try {
    await navigator.clipboard.writeText(url);
    notify(local ? "Local link copied. Use a network address for other devices." : "Invite link copied.");
  } catch {
    dialog("copy", "Invite link", `<input aria-label="Invite link" readonly value="${esc(url)}">`);
    modal.querySelector("input").select();
  }
}
function proof() {
  dialog("proof", "One possible culprit", `<p>The case starts with a hidden culprit. Connect three pairs of records to test every guest. Rumours and map stories cannot change the evidence.</p>
    <p>A solver checks every guest. One fits all three deductions. Any two still leave a choice. After voting, remove any record to test the case yourself.</p>
    <p>When someone leaves, the solver checks the replacement records again. A guest’s private story never changes hands.</p>
    ${button("close", "Back to the case", "btn primary wide")}`, "Case verified");
}

modal.addEventListener("close", () => { if (!modal.open) panel = null; });
modal.addEventListener("click", e => {
  const r = modal.getBoundingClientRect();
  if (e.target === modal && (e.clientX < r.left || e.clientX > r.right ||
      e.clientY < r.top || e.clientY > r.bottom)) modal.close();
});
document.addEventListener("submit", e => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  if (e.target.id === "entry") move(panel === "host" ? "create" : "join", data);
  if (e.target.id === "interview-form") ask(data.question);
  if (e.target.id === "clock-form") move("clock", {at: Math.floor(new Date(data.when).getTime()/1000)});
  if (e.target.id === "wish-form") move("wish",{text:data.wish});
});
document.addEventListener("click", event => {
  const target = event.target.closest("[data-action]");
  if (!target || target.disabled) return;
  const action = target.dataset.action, seat = Number(target.dataset.seat);
  if (presenting && !["fullscreen","sound","fireworks"].includes(action)) return;
  switch (action) {
    case "display": displayOptions(); break;
    case "copy-display": copyDisplay(); break;
    case "resetScreen": move(action); break;
    case "fullscreen":
      (document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()).catch(()=>notify("Full screen unavailable."));
      break;
    case "home": if (state) leave(); else window.scrollTo(0, 0); break;
    case "host": showEntry(false); break;
    case "join": showEntry(true); break;
    case "how": how(); break;
    case "proof": proof(); break;
    case "close": modal.close(); break;
    case "sound": sound = !sound; announce(); navigation(); break;
    case "listen": sound = true; announce(); navigation(); break;
    case "clock": clockSettings(); break;
    case "practice": move("clock",{at:Math.round(hotelNow()+1200)}); break;
    case "no-clock": move("clock",{at:0}); break;
    case "interview": interview(); break;
    case "understudy": interview(state.round, state.players.findIndex(p=>p.away)); break;
    case "standin": interview(talkIndex, seat); break;
    case "staff": interview(seat); break;
    case "suggest": ask(target.dataset.value); break;
    case "deduce": move("deduce",{round:state.round, choice:target.dataset.value}); break;
    case "intro": dialog("intro","Introduce yourself?",`<p>The guest list will show you as ${esc(state.role)} for the rest of the game. Your secret and objective stay private.</p>${button("introduce","Share my role","btn primary wide")}`); break;
    case "introduce": case "mission": move(action); break;
    case "all-clues": omitted.clear(); refreshReplay(); break;
    case "wish": wishDialog(); break;
    case "fireworks": fireworks(); break;
    case "postcard": {
      const a=document.createElement("a");
      a.href=$("#postcard").toDataURL("image/png");
      a.download="Frostfall-Hotel.png";a.click();break;
    }
    case "demo": case "start": case "takeover": move(action); break;
    case "bluff-demo": move("demo",{mode:"deception"}); break;
    case "mode": move("mode",{mode:target.dataset.mode}); break;
    case "file": caseFile(); break;
    case "tip-menu": tipMenu(); break;
    case "challenge-menu": challengeMenu(); break;
    case "challenge": case "tip": move(action,{round:state.round,suspect:seat}); break;
    case "predict": move(action,{round:state.round,seat}); break;
    case "floor": move(action,{round:state.round,index:seat}); break;
    case "continue": move(action,{round:state.round}); break;
    case "theory": finalChoice = target.dataset.value; render(); break;
    case "reveal": move(action); break;
    case "copy": copyInvite(); break;
    case "guests": guests(); break;
    case "leave": leave(); break;
    case "exit":
      modal.close();
      if (state.phase === "end") reset(); else move("leave");
      break;
    case "secret": showSecret = !showSecret; render(); break;
    case "share": move("share", {round: state.round, suspect: seat, setting:target.dataset.setting}); break;
    case "next": move("next", {round: state.round}); break;
    case "confirm-cover": confirmCover(seat); break;
    case "simulate": confirmCover(state.players.findIndex(p => p.bot && !p.away)); break;
    case "cover": modal.close(); move("cover", {seat, name: target.dataset.name}); break;
    case "mark":
      if (marks.has(seat)) marks.delete(seat); else marks.add(seat);
      render(); break;
    case "reset": marks.clear(); render(); break;
    case "select":
      if (!me().voted) { selection = seat; marks.delete(seat); render(); }
      break;
    case "vote": if (selection !== null && finalChoice) {
      for (const [award, nominee] of Object.entries(nominations)) if (state.players[nominee].away) delete nominations[award];
      move("vote", {seat: selection, choice:finalChoice, awards:nominations});
    } break;
  }
});
if (presenting) {
  if (session) {notify("Connecting display…"); connect();}
  else displayOff();
} else {
  home();
  if (session) { notify("Rejoining the table…"); connect(); }
  else if (invited) showEntry(true);
}

// Slow foreground snow. Leave the illustration still for reduced-motion devices.
if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const canvas = $("#snow"), ctx = canvas.getContext("2d");
  const flakes = Array.from({length: 68}, () => ({
    x: Math.random(), y: Math.random(), speed: 0.01 + Math.random() * 0.025,
    r: 0.6 + Math.random() * 1.3, alpha: 0.12 + Math.random() * 0.55,
  }));
  let last = 0;
  function drift(now) {
    requestAnimationFrame(drift);
    if (now - last < 40) return;
    last = now;
    if (canvas.width !== innerWidth || canvas.height !== innerHeight) {
      canvas.width = innerWidth; canvas.height = innerHeight;
    }
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const f of flakes) {
      ctx.fillStyle = "rgba(245,249,255," + f.alpha + ")";
      ctx.beginPath();
      ctx.arc(((f.x + now * f.speed / 5500) % 1) * canvas.width,
          ((f.y + now * f.speed / 1400) % 1) * canvas.height, f.r, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  requestAnimationFrame(drift);
}
