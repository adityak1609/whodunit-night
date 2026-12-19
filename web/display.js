"use strict";

// The audience gets an independent tab, connection and server-issued credential.
// Never look up a player's saved seat when the URL identifies a shared display.
const screenCode = new URL(location.href).searchParams.get("screen");
const presenting = screenCode !== null;
function audienceSession(key) {
  const credential = location.hash.slice(1);
  if (credential) {
    const entry = {code:screenCode, token:credential};
    history.replaceState(null, "", location.pathname+location.search);
    sessionStorage.setItem(key,JSON.stringify(entry));
    return entry;
  }
  return JSON.parse(sessionStorage.getItem(key)||"null");
}
function screenLink(){
  return location.origin+"/?screen="+state.code+"#"+state.screenKey;
}
function displayOptions(){
  if (!host()) return;
  dialog("display","Shared screen",`<p>Share just the display tab on your call. Your phone keeps your private role, clues and votes. Use the display’s sound for the group.</p>
    <a class="btn primary wide launch" target="_blank" rel="noopener noreferrer" href="${esc(screenLink())}">Open display tab ${icon("arrow")}</a>
    ${button("copy-display","Copy link for a TV or laptop","btn secondary wide")}
    <small>One screen at a time. Anyone with this link can see public evidence until you reset it.</small>
    ${button("resetScreen","Disconnect display & reset link","link wide")}`,"Host controls");
}
async function copyDisplay(){
  const uri = screenLink();
  try {
    await navigator.clipboard.writeText(uri);
    modal.close();
    notify("Display link copied. Open it on your second device.");
  } catch {
    dialog("copy-display","Display link",`<p>Paste on the device you plan to share.</p><input readonly aria-label="Display link" value="${esc(uri)}">`);
    modal.querySelector("input").select();
  }
}

function displayNav(){
  nav.innerHTML = `<span class="viewer-label">Read-only display</span>`+
    button("sound",icon(sound?"sound":"mute")+`<span>Sound ${sound?"on":"off"}</span>`,
    "sound",`aria-label="Sound ${sound?"on":"off"}" aria-pressed="${sound}"`)+
    (document.fullscreenEnabled ? button("fullscreen", "Full screen","link"):"");
}
function displayOff(){
  document.body.className="game audience";
  nav.innerHTML="";
  main.innerHTML=`<section class="tribunal"><h2>Display disconnected</h2><p>Ask the host for the latest display link.</p></section>`;
}
function publicLedger(){
  const acts=state.acts;
  return `<section class="ledger panel">
    <div class="kicker">Evidence board</div>
    <table><thead><tr><th>Guest</th>${acts.map(a=>`<th>${esc(a.unit)}</th>`).join("")}</tr></thead>
    <tbody><tr class="criterion"><td>Test</td>${acts.map(a=>`<td>${a.target?(a.key==="photo"?"≠ ":"")+esc(a.target):icon("lock")}</td>`).join("")}</tr>
    ${state.suspects.map((s,i)=>`<tr><td>${esc(s.role)}</td>
      ${acts.map(a=>`<td>${a.facts[i]?a.facts[i].map(esc).join(" / "):"—"}</td>`).join("")}</tr>`).join("")}
    </tbody></table></section>`;
}
function displayScene(){
  const act=state.acts.at(-1);
  const received=Object.keys(act.facts).length;
  return `<div class="public-case"><section class="news">
    <div class="kicker">Act ${roundNames[state.round]} · ${received}/${state.size} observations</div>
    <h2>${esc(act.title)}</h2>
    ${focusLine(act)}${roomMap(true)}${rumours()}
    <div class="pair">${act.links.map((record,i)=>record?`<article><strong>${esc(record.title)}</strong><p>${esc(record.text)}</p></article>`:
      `<article class="missing">${icon("lock")} Record ${i+1} sealed</article>`).join("")}</div>
    <p class="question">${esc(act.explanation || act.question)}</p>${tipBanner()}
    ${state.size>state.attending?`<small class="archived">${state.size-state.attending} away · The archive keeps every suspect in play</small>`:""}
    </section>${publicLedger()}</div>`;
}
function displayBody(){
  const s=state;
  switch (s.phase) {
    case "lobby": return `<section class="screen-intro">
      <div class="kicker">${esc(s.place.name)} · New Year’s Eve</div>
      <h1>Whodunit<br><em>Night</em></h1>
      <p>Join on your phone</p><strong class="big-code">${s.code}</strong>
      <p>${s.attending} of 11 guests · ${modeNames[s.mode]} mode</p></section>`;
    case "play": return displayScene();
    case "poll":
    case "vote": {
      const final=s.phase==="vote";
      const count=final?s.sealed:s.responses;
      return `<section class="tribunal waiting">
        <div class="kicker flourish">${final?"The Midnight Trial":"Secret poll · Act "+roundNames[s.round]}</div>
        <h2>${final?"Seal your accusation":"Who do you suspect?"}</h2>
        <div class="seal">${count}/${s.attending}</div>
        <p>${final?"Make your last deduction and vote on your phone.":"Choose a suspect or pass on your phone."}</p>
        <progress value="${count}" max="${s.attending}"></progress>
        </section>`;
    }
    case "debate": return debate(true);
    case "curtain": return curtain(true);
    case "end": {
      const v=s.verdict;
      return `<div class="public-case finale"><section class="news">
        <div class="kicker">${s.mode==="deception" ? (v.caught?"The killer was caught":"The killer escaped") : "The truth at midnight"}</div>
        <h2>${esc(s.suspects[v.culprit].role)}</h2>
        <p>${v.correct} of ${v.total} accused the murderer.</p>
        ${s.acts.map(a=>`<div class="proof-line">${icon("check")} ${esc(a.explanation)}</div>`).join("")}
        ${button("fireworks","Replay fireworks","link")}
        </section>${trend()}</div>`;
    }
  }
}
function displayRender(){
  document.body.className="game audience";
  document.title="Shared screen · Whodunit Night";
  displayNav();
  main.innerHTML=clockMarkup()+displayBody();
  ticker();
  trialTicker();
}
