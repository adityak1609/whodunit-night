"use strict";

let driftMs = 0, lastMidnight = 0, voiceToken = 0, voiceFile, ambience, captionTimer;
let sparksFrame;
function hotelNow() { return (Date.now()+driftMs)/1000; }
function clockMarkup() {
  if (!state.deadline) return "";
  return `<div class="clock-bar">${icon("time")}<strong id="left"></strong><span id="pace"></span></div>`;
}
function clockSettings() {
  const target = new Date((state.deadline || hotelNow()) * 1000);
  if (!state.deadline) target.setHours(24,0,0,0);
  const date = new Date(target.getTime() - target.getTimezoneOffset()*60000).toISOString().slice(0,16);
  dialog("clock","Time the finale",`<p>Pick midnight in your city or a rehearsal time in the next six hours. Everyone sees the same countdown, with reminders to move the game along. The vote stays yours.</p>
    <form id="clock-form"><label>Finish at your local time<input type="datetime-local" name="when" required value="${date}"></label>
    <button class="btn primary" type="submit">Set countdown</button></form>
    ${button("practice","Rehearse for 20 minutes","link wide")}
    ${state.deadline ? button("no-clock","Remove countdown","link wide") : ""}`,"Countdown mode");
}
function ticker() {
  if (!state?.deadline || !$("#left")) return;
  const seconds = Math.ceil(state.deadline - hotelNow());
  const two = s => String(s).padStart(2,"0");
  $("#left").textContent = seconds <= 0 ? "Time to toast!" :
    `${two(Math.floor(seconds/3600))}:${two(Math.floor(seconds/60)%60)}:${two(seconds%60)}`;
  const at = new Date(state.deadline*1000).toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
  let pace = "Finale at " + at + " your time";
  if (state.phase === "play" && seconds > 0) {
    const end = state.started + (state.deadline - state.started) * [.27,.54,.81][state.round];
    const minutes = Math.ceil((end - hotelNow())/60);
    pace = minutes > 0 ? `Aim to wrap this act in ${minutes} min` : "Wrap this act when you’re ready";
  } else if (seconds <= 0) pace = state.phase === "end" ? "Happy New Year!" : "Finish at your own pace";
  $("#pace").textContent = pace;
  if (seconds <= 0 && lastMidnight !== state.deadline) {
    lastMidnight = state.deadline;
    fireworks();
    if (sound) bells();
  }
}
setInterval(ticker, 500);

function silence() {
  voiceToken++;
  if (voiceFile) { voiceFile.pause(); voiceFile = null; }
  if ("speechSynthesis" in window) speechSynthesis.cancel();
  if (ambience) { ambience.disconnect(); ambience = null; }
  clearTimeout(captionTimer);
  $("#caption").hidden = true;
}
function note(freq, at, length, volume) {
  const oscillator = audio.createOscillator(), env = audio.createGain();
  const start = audio.currentTime + at;
  oscillator.frequency.value = freq;
  env.gain.setValueAtTime(0.0001,start);
  env.gain.exponentialRampToValueAtTime(volume,start+0.025);
  env.gain.exponentialRampToValueAtTime(0.0001,start+length);
  oscillator.connect(env).connect(ambience);
  oscillator.start(start); oscillator.stop(start+length+.05);
}
function bells() {
  if (!audio || !ambience) return;
  for (let j=0;j<12;j++) {
    note(196,j*.66,1.9,.056);
    note(586,j*.66,1.4,.015);
  }
}
function storm() {
  const noise=audio.createBuffer(1, audio.sampleRate * 3, audio.sampleRate);
  const samples=noise.getChannelData(0);
  for(let i=0;i<samples.length;i++) samples[i]=Math.random()*2-1;
  const source=audio.createBufferSource(), f=audio.createBiquadFilter(), g=audio.createGain();
  source.buffer=noise; source.loop=true; f.type="lowpass";
  const now=audio.currentTime;
  f.frequency.setValueAtTime(220,now);
  f.frequency.linearRampToValueAtTime(940,now+1.8);
  f.frequency.linearRampToValueAtTime(210,now+4);
  g.gain.setValueAtTime(.07,now);g.gain.linearRampToValueAtTime(0,now+6);
  source.connect(f).connect(g).connect(ambience);source.start();source.stop(now+6);
}
function announce() {
  silence();
  if (!sound) return;
  const token = voiceToken;
  const phase = state?.phase;
  const clips = phase === "play" ? [...(state.round === 0 ? [state.venue==="hotel" ? "intro":state.venue] : []),state.acts.at(-1).key] :
    phase === "end" ? [state.suspects[state.verdict.culprit].role.replaceAll(" ","-")] :
    phase === "debate" ? [state.cue] :
    ["vote", "poll", "curtain"].includes(phase) ? [phase] : ["arrival"];
  if (window.AudioContext) {
    audio ||= new AudioContext();
    audio.resume().catch(()=>{});
    ambience = audio.createGain();
    ambience.connect(audio.destination);
    if (clips[0] === "arrival") {
      storm();
      [293.66,220,349.23,392].forEach((root,i)=>{
        note(root/2,i*1.26,1.3,.06);
        for(const offset of [.42,.84]) {
          note(root,i*1.26+offset,.58,.025);
          note(root*1.5,i*1.26+offset,.58,.019);
        }
      });
    } else if (["intro","express","lodge"].includes(clips[0])) {
      note(59,0,.48,.19); storm(); bells();
      document.body.classList.remove("blackout");
      requestAnimationFrame(()=>document.body.classList.add("blackout"));
    } else if (phase === "end") [392,494,587,784].forEach((f,i)=>note(f,.19*i,1.5,.045));
    else note(440,0,1.4,.038);
  }
  function playNext() {
    if (!sound || token !== voiceToken) return;
    const clip = clips.shift(), words = window.LINES[clip];
    if (!words) {$("#caption").hidden = true; return;}
    const caption = $("#caption");
    caption.textContent = words; caption.hidden = false;
    let done=false;
    function finish(){
      if (done || token!==voiceToken) return;
      done=true;
      clearTimeout(captionTimer);
      captionTimer=setTimeout(playNext,400);
    }
    captionTimer=setTimeout(finish,15000);
    function browserVoice() {
      if (token !== voiceToken || done) return;
      if (!("speechSynthesis" in window)) {
        clearTimeout(captionTimer); captionTimer=setTimeout(finish,5600); return;
      }
      const line=new SpeechSynthesisUtterance(words);
      line.lang="en-US"; line.rate=.94;
      line.onend=finish;
      line.onerror=()=>{if(token===voiceToken) captionTimer=setTimeout(finish,5200);};
      speechSynthesis.speak(line);
    }
    if (window.POLLY) {
      voiceFile = new Audio("/voice-"+clip+".mp3");
      voiceFile.onended=finish;
      voiceFile.play().catch(browserVoice);
    } else browserVoice();
  }
  playNext();
}
function fireworks() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const canvas=$("#fireworks"), ctx=canvas.getContext("2d");
  canvas.width=innerWidth; canvas.height=innerHeight;
  cancelAnimationFrame(sparksFrame);
  const start=performance.now();
  const stars = Array.from({length:9},(_,i)=>{
    const x=(.08+.84*Math.random())*innerWidth, y=(.09+.32*Math.random())*innerHeight;
    const tint=["#ffd98b","#b6ecff","#ff9884"][i%3];
    return Array.from({length:54},(_,j)=>{
      const angle=j*Math.PI*2/54, v=55+140*Math.random();
      return {x,y,vx:Math.sin(angle)*v,vy:Math.cos(angle)*v,tint,delay:.46*i};
    });
  }).flat();
  function paint(now) {
    ctx.clearRect(0,0,canvas.width,canvas.height);
    for(const s of stars){
      const t=(now-start)/1000-s.delay;
      if(t<0||t>=1.5) continue;
      ctx.strokeStyle=s.tint;ctx.globalAlpha=1-t/1.5;ctx.lineWidth=2;
      ctx.beginPath();
      for (const dt of [Math.max(0,t-.06),t]){
        const dx=1-Math.exp(-1.5*dt);
        ctx.lineTo(s.x+s.vx*dx,s.y+s.vy*dx+52*dt*dt);
      }
      ctx.stroke();
    }
    if(now-start<5500) sparksFrame=requestAnimationFrame(paint);
  }
  sparksFrame=requestAnimationFrame(paint);
}
function party() {
  return `<section class="panel wishes"><div class="kicker">New Year’s Eve</div><h3>To the year ahead</h3>
    <p>Leave a resolution for the people at this table.</p>
    ${state.wishes.map(w=>`<article><strong>${esc(state.players[w.seat].name)}</strong> ${esc(w.text)}</article>`).join("")}
    ${button("wish",state.wishes.some(w=>w.seat===state.me) ? "Edit resolution" : "Add a resolution","btn secondary")}
    <div class="portrait"><canvas id="postcard" width="1440" height="960" aria-label="Illustrated group keepsake"></canvas></div>
    ${button("postcard","Save group keepsake","btn primary")}
    ${button("fireworks","Replay fireworks","link wide")}</section>`;
}
function wishDialog() {
  const mine=state.wishes.find(w=>w.seat===state.me);
  dialog("wish","A toast to next year",`<form id="wish-form"><label>Visible to this room
      <input name="wish" required maxlength="110" value="${esc(mine?.text || "")}" placeholder="This year I’ll…"></label>
    <button class="btn primary">Post resolution</button></form>`,"Resolution board");
}
async function drawPostcard() {
  const c=$("#postcard");
  if (!c) return;
  const guests=state.players, ctx=c.getContext("2d");
  const scene = new Image();scene.src=state.venue==="hotel"?"/frostfall.png":"/scene-"+state.venue+".png";
  await Promise.all([scene.decode(),document.fonts.ready]);
  if(!c.isConnected) return;
  ctx.drawImage(scene,0,0,1440,810);
  const shade=ctx.createLinearGradient(0,250,0,850);
  shade.addColorStop(0,"#05142518");shade.addColorStop(1,"#061423");
  ctx.fillStyle=shade;ctx.fillRect(0,0,1440,960);
  ctx.strokeStyle="#f3cc86";ctx.lineWidth=2;ctx.strokeRect(26,26,1388,908);
  ctx.fillStyle="#f3cc86";ctx.font="bold 24px DM";ctx.fillText("NEW YEAR’S EVE    ✦    "+state.place.name.toUpperCase(),85,116);
  ctx.fillStyle="#fff4da";ctx.font="600 104px Playfair";ctx.fillText("Whodunit",80,250);
  ctx.fillStyle="#f3cc86";ctx.font="italic 99px Playfair";ctx.fillText("Night",80,353);
  ctx.font="26px DM";ctx.fillStyle="#fff4da";
  ctx.fillText(guests.length + " guests   ·   One solved mystery",85,420);
  const step=Math.min(224,1290/guests.length);
  // A group of masked silhouettes in the snow. The postcard never maps
  // the cast to seats or includes secrets, votes, the verdict or wishes.
  guests.forEach((p,i)=>{
    const x=720+(i-(guests.length-1)/2)*step;
    ctx.save();ctx.translate(x,631-17*(i%3));
    const colour=["#bb5140","#478886","#bc854d","#456499"][i%4];
    function oval(x,y,w,h,fill) {ctx.beginPath();ctx.ellipse(x,y,w,h,0,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();}
    oval(0,85,step*.48,75,colour);
    oval(0,0,43,56,"#101c31");
    oval(-18,-7,26,18,"#ffdd9b");oval(18,-7,26,18,"#ffdd9b");
    for(const sign of [-1,1]) oval(sign*17,-8,10,6,"#172a42");
    if(i%2===0){ctx.fillStyle="#0a1b32";ctx.fillRect(-39,-85,78,45);ctx.fillRect(-56,-48,112,11);ctx.fillStyle=colour;ctx.fillRect(-39,-55,78,7);}
    else {oval(0,-49,43,29,colour);oval(0,-79,12,12,"#ffdd9b");}
    ctx.fillStyle="#ffdb93";ctx.font="600 30px Playfair";ctx.textAlign="center";
    ctx.fillText(Array.from(p.name)[0].toUpperCase(),0,95);ctx.restore();
  });
  ctx.fillStyle="#08182b";ctx.fillRect(39,745,1362,171);
  ctx.textAlign="center";
  guests.forEach((p,i)=>{
    const x=720+(i-(guests.length-1)/2)*step;
    ctx.font="bold 23px DM";ctx.fillStyle="#ffdf9e";ctx.fillText(p.name,x,795,step-9);
    ctx.font="20px DM";ctx.fillStyle="#d6e2ed";ctx.fillText(p.city,x,833,step-9);
  });
  ctx.font="italic 26px Playfair";ctx.fillStyle="#fff4d9";ctx.fillText("Together at midnight",720,890);
}
