"use strict";
const venues = {hotel:"Frostfall Hotel",express:"Aurora Express",lodge:"Lantern Lodge"};
let selectedRoom=0;
function chooser(solo=false){
  return `<div class="venues">${Object.entries(venues).map(([id,name])=>button(solo?"tour":"venue",
    `<img src="/scene-${id}.png" alt=""><span>${name}</span>`,"",
    `data-venue="${id}" aria-pressed="${!solo&&state?.venue===id}"`)).join("")}</div>`;
}
function lobbyCases(){
  return `${host()?chooser():""}<small>${esc(state.place.story)}</small>
  ${host()?button("study",(state.study?"✓ Playtest on":"Enable playtest"),"link",`aria-pressed="${!!state.study}"`):""}
  ${state.study?"<small>Optional reactions and a feedback survey. No microphone or camera.</small>":""}`;
}
function roomMap(publicView=false){
  const count=state.map.filter(m=>m.status==="open").length;
  return `<div class="atlas"><div class="row"><strong>${publicView?"Discoveries":"Search the rooms"}</strong><small>${count}/3 unlocked</small></div>
   <div class="cutaway"><img src="/scene-${state.venue}.png" alt="${esc(state.place.name)} cutaway">
   <div class="pin-row">${state.map.map((m,i)=>button("room",`<b>${m.status==="open"?"✓":m.status==="found"?"?":i+1}</b><span>${esc(state.place.rooms[i])}</span>`,
     m.status,`data-seat="${i}" ${publicView?"disabled":""}`)).join("")}</div></div></div>`;
}
function openRoom(i){
  selectedRoom=i;
  const m=state.map[i];
  dialog("room",esc(state.place.rooms[i]),`<div class="zoom r${i}"><img src="/scene-${state.venue}.png" alt=""></div>
    <h3>${esc(m.object)}</h3>
    ${m.status==="hidden"?`<p>Search here for a lock. The first guest to solve it earns one ability charge. Everyone gets a case hint and a piece of Vale’s story.</p>${button("inspect","Search here","btn primary wide")}`:
      m.status==="found"?`<p>${esc(m.question)}</p><div class="choices">${m.choices.map(v=>button("unlock",esc(v),"btn secondary",`data-value="${esc(v)}"`)).join("")}</div>`:
      `<p>${esc(m.fragment)}</p><small>Background story · No suspect is ruled out</small><aside class="tip"><strong>${esc(m.title)}</strong><p>${esc(m.hint)}</p></aside>`}
      <div class="advance">${button("room","Previous room","link",`data-seat="${(i+2)%3}"`)}${button("room","Next room","link",`data-seat="${(i+1)%3}"`)}</div>`,
    "Explore · "+esc(state.place.name));
}
function rumours(){
  return state.rumours.length ? `<aside class="tip"><strong>Rumours · No proof of guilt</strong>${state.rumours.map(r=>`<p>${esc(r)}</p>`).join("")}</aside>`:"";
}
function powerButton(){
  return button("power",state.invitation?.status==="offered"?"New pact · Respond":"Ability & secret pact","link");
}
function abilityPanel(){
  const t=state.talent,b=state.bond,incoming=state.invitation;
  const status={offered:"Waiting for a reply",exposed:"Exposed to the table",kept:"Pact kept · Both gained a charge",closed:"Connection unavailable"};
  dialog("power",esc(t.name),`<p>${esc(t.effect)}</p>
    <small>${t.energy} charges · Once per act. Earn more by opening a room or keeping a pact.</small>
    ${button("ability",t.ready?"Use ability":t.used?"Used this act":!t.energy?"Out of charges":"Waiting for the right moment","btn primary wide",t.ready?"":"disabled")}
    ${t.notes.map(n=>`<aside class="tip">Act ${n.act+1} · ${esc(n.text)}</aside>`).join("")}
    ${incoming?.status==="offered"?`<article class="contract"><h3>A pact for you</h3><p>${esc(incoming.story)}</p>
    <small>Keep it for one charge each. Expose the rumour to everyone for two charges for yourself.</small>
    <div class="choices">${button("answerPact","Protect","btn primary",'data-value="kept"')}${button("answerPact","Expose","btn secondary",'data-value="exposed"')}</div></article>`:""}
    <article class="contract"><h3>${b.name?"Your link to "+esc(b.name):"Your connection"}</h3>
    ${b.story?`<p>${esc(b.story)}</p>`:""}
    ${b.status==="new"?`<small>Offer this guest a pact. They can protect the story for one charge each or publish it for two charges. Your motive stays private.</small>${button("offer","Offer a pact","btn secondary wide")}`:
     `<small>${status[b.status]}</small>`}</article>`,"Private · "+esc(state.job));
}
function reactions(){
  if(!state.study)return "";
  return `<div class="react"><small>Optional playtest reaction · Shared as totals after play</small>
   ${["Surprised","Laughing","Lost","Solved it"].map(v=>button("react",v,"",`data-value="${v}" aria-pressed="${state.reactions[state.round]===v}"`)).join("")}
   ${Object.keys(state.reactions).length?button("withdraw","Clear reactions","link"):""}</div>`;
}
function feedbackPanel(){
  const f=state.feedback||{};
  const score=(k,title)=>`<label>${title}<select name="${k}" required><option value="">Select a score</option>${[1,2,3,4,5].map(n=>`<option ${f[k]===n?"selected":""} value="${n}">${n} / 5</option>`).join("")}</select></label>`;
  dialog("feedback","How was the game?",`<form id="feedback-form">${score("fun","How fun was it?") }${score("clarity","How clear were the rules?")}
    <label>Would you play again?<select name="again"><option value="yes">Yes</option><option value="no" ${f.again===false?"selected":""}>No</option></select></label>
    <label>Optional quote for the demo<input maxlength="180" name="quote" value="${esc(f.quote||"")}" placeholder="Leave out personal information"></label>
    <label class="consent"><input type="checkbox" name="permission" ${f.quote?"checked":""}>Allow my quote in the demo</label>
    <label class="consent"><input type="checkbox" name="share" required>I agree to share scores as totals and any approved quote with the host.</label>
    <small>The host can export after three replies. Withdrawing here cannot recall an earlier export.</small>
    <button class="btn primary">Submit feedback</button></form>`,"Optional playtest");
}
function survey(){
  if(!state.study)return "";
  const r=state.report;
  return `<section class="panel survey"><div class="kicker">Optional playtest</div>
    ${button("feedback",state.feedback?"Edit feedback":"Rate this game","btn primary")}
    ${state.feedback||Object.keys(state.reactions).length?button("withdraw","Withdraw feedback & reactions","link wide"):""}
    ${r?`<p>${r.responses} responses from ${r.seats} seats</p>${r.responses>=3?
    `<p>Fun ${r.fun}/5 · Clarity ${r.clarity}/5 · ${r.again} would play again</p>${button("report","Download playtest report","btn secondary")}`:
    "<small>Totals and approved quotes unlock at three responses.</small>"}`:""}</section>`;
}
function playTune(pattern){
  if(!window.AudioContext)return notify("H means high and L means low.");
  audio ||= new AudioContext(); audio.resume();
  [...pattern].forEach((v,i)=>{
    const start=audio.currentTime+i*.4,osc=audio.createOscillator(),gain=audio.createGain();
    osc.frequency.value=v==="H"?660:330;gain.gain.setValueAtTime(.08,start);
    gain.gain.exponentialRampToValueAtTime(.0001,start+.32);osc.connect(gain).connect(audio.destination);
    osc.start(start);osc.stop(start+.34);
  });
}
function listenNotes(act){
  if(act.key!=="chime")return "";
  return `<div class="tabs">${act.choices.map(v=>button("tune",icon("play")+v,"",`data-value="${v}"`)).join("")}</div>`;
}
function refreshSidePanel(){
  if(!modal.open)return;
  if(panel==="room")openRoom(selectedRoom);
  if(panel==="power")abilityPanel();
}
document.addEventListener("click",event=>{
  const el=event.target.closest("[data-action]");
  if(!el||el.disabled||presenting)return;
  const {action,venue,value,seat}=el.dataset;
  if(action==="cases")return dialog("cases","Choose a case",chooser(true),"Solo detective · Nine simulated guests");
  if(action==="tour"){modal.close();return move("demo",{venue});}
  if(action==="venue")return move(action,{venue});
  if(!state)return;
  if(action==="tune")playTune(value);
  if(action==="room")openRoom(Number(seat));
  if(action==="power")abilityPanel();
  if(action==="feedback")feedbackPanel();
  if(action==="study")move("study",{enabled:!state.study});
  if(["ability","offer","answerPact","inspect","unlock","react","withdraw"].includes(action))
    move(action,{round:state.round,room:selectedRoom,answer:value,choice:value,value});
  if(action==="report"&&state.report?.responses>=3){
    const link=document.createElement("a");
    link.href=URL.createObjectURL(new Blob([JSON.stringify(state.report,null,2)],{type:"application/json"}));
    link.download="Whodunit-playtest.json";link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),10000);
  }
});
document.addEventListener("submit",event=>{
  if(event.target.id!=="feedback-form")return;
  event.preventDefault();
  const f=Object.fromEntries(new FormData(event.target));
  move("feedback",{fun:Number(f.fun),clarity:Number(f.clarity),again:f.again==="yes",quote:f.quote,share:!!f.share,permission:!!f.permission});
});
