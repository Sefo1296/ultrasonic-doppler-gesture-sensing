"use strict";

const $ = id => document.getElementById(id);
const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
function shape(parent, tag, attrs) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, val] of Object.entries(attrs)) node.setAttribute(name, val);
  $(parent).appendChild(node);
  return node;
}

for (let row = 0; row < 5; row++) {
  const width = 300 + row * 11;
  const advance = width / 14;
  for (let i = 0; i < 14; i++) {
    if (row === 4 && i > 4 && i < 10) continue;
    shape("keys","rect",{
      x:300 - width / 2 + advance * i, y:255 + row * 8,
      rx:1.6, height:6, width: advance * (row === 4 && i === 4 ? 6 : 1) - 2
    });
  }
}
for (let i = 0; i < 6; i++) {
  const r = 18 + i*12;
  for (const [side, x] of [["leftEcho",119],["rightEcho",481]]) {
    shape(side, "ellipse", {cx:x,cy:276,rx:r,ry:r*.47,opacity:.96-i*.135});
  }
}
const names = ["Sound in motion", "Eight signal paths", "Reading the echo", "Gesture control"];
let slide = 0;
function wave(index) {
  $("wave").replaceChildren();
  for (const [set, color] of [[0, "#9bd4ab"], [1, "#ff9f65"]]) {
    for (let j = 0; j < 22; j++) {
      const t = j/21;
      let d = "";
      for (let i=0; i<=170; i++) {
        const u = i/170;
        const freq = 6 + index * 1.1;
        const peak = .37 + set*.31 + t*.1;
        const amp = (9+38*Math.exp(-(((u-peak)*3.6)**2)));
        const y = 177 + (set ? 1:-1) * amp * Math.sin(freq*u + t*2.05 + 1.6*set + index)
                + (t-.5)*31;
        d += (i ? "L":"M") + (130+2*i) + "," + y.toFixed(1);
      }
      shape("wave","path",{d,stroke:color,"stroke-width":.95,opacity:.43+.5*t,fill:"none"});
    }
  }
}
wave(slide);

// This illustration sends no events to Studio. Every click illustrates a
// complete command including the neutral return, with no audio or camera API.
const moves = {
  left:   ["translateX(-131px) rotate(-16deg)", "Previous slide"],
  right:  ["translateX(96px) rotate(13deg)", "Next slide"],
  toward: ["translate(0,26px) scale(.84)", "Start on slide 1"],
  away:   ["translate(-18px,-38px) scale(1.12)", "Exit slide control"]
};
const controls = Array.from(document.querySelectorAll("[data-move]"));
let active = true;
let timer;
let moving;
function demonstrate(button) {
  const move = button.dataset.move;
  const [position, action] = moves[move];
  const starting = !active;
  active = move !== "away";
  if (move === "toward") slide = 0;
  if (move === "left") slide = (slide + 3) % 4;
  if (move === "right") slide = (slide + 1) % 4;
  $("counter").textContent = active ? "0" + (slide+1) + " / 04" : "OFF";
  $("slide-title").textContent = active ? names[slide] : "Controls off";
  $("sim-result").textContent = !active ? "Controls off · Tap any gesture to simulate again" :
    (starting && move !== "toward" ? "Resumed · " : "") + action + (move==="toward" ? "" : " · " + (slide+1) + " of 4");
  wave(slide);
  controls.forEach(item=>item.classList.toggle("active",item===button));
  clearTimeout(timer);
  moving?.cancel();
  if (!reduced.matches) {
    moving = $("palmMove").animate([
      {transform:"none"}, {transform:position,offset:.38}, {transform:position,offset:.60}, {transform:"none"}
    ], {duration:970, easing:"cubic-bezier(.32,.04,.26,1)"});
    $("slide-title").animate([{opacity:0,transform:"translateY(5px)"},{opacity:1,transform:"none"}],{duration:300});
  }
  timer = setTimeout(()=>button.classList.remove("active"), reduced.matches ? 250 : 900);
}
controls.forEach(button=>button.addEventListener("click",()=>demonstrate(button)));
$("demo").addEventListener("keydown",ev=>{
  const i=["ArrowLeft","ArrowRight","ArrowDown","ArrowUp"].indexOf(ev.key);
  if(i<0 || ev.altKey || ev.metaKey || ev.ctrlKey) return;
  ev.preventDefault();
  if (!ev.repeat) {
    controls[i].focus({preventScroll:true});
    controls[i].click();
  }
});

const views = {
  monitor:["Doppler Studio Monitor during silent replay",
    "Watch both frequency shifts and the estimated radial speed. The last event shows the final direction once the gesture ends."],
  slides:["A right swipe leaves slide 2 visible while the controller waits for a return",
    "Swipe left or right to navigate. Move toward the laptop to start, or away to exit. The slide demo runs inside Studio."],
  guided:["Guided study preview with separate targets and measured readings",
    "Compare the prompt with your gesture, speed and signed displacement. The balanced study hides predictions until you save your decision."]
};
function choose(selector, render) {
  const buttons = document.querySelectorAll(selector);
  buttons.forEach(button=>button.addEventListener("click",()=>{
    buttons.forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
    render(button.dataset);
  }));
}
choose("[data-view]",({view})=>{
  const [alt, description]=views[view];
  $("workspace").src = "screens/v1.5/" + view + ".png";
  $("workspace").alt = alt;
  $("view-copy").textContent = description;
  if(!reduced.matches) $("workspace").animate([{opacity:.45},{opacity:1}],{duration:230});
});
choose("[data-mode]",({mode})=>{
  const guided = mode==="guided";
  const values = guided ? [20,24] : [18,22];
  ["signal","model"].forEach((key,i)=>{
    $(key).textContent = values[i]+" / 27";
    $(key+"bar").style.width = values[i]/27*100 + "%";
  });
  $("condition").textContent = guided ?
    "A recorded cue opened the detector. Both versions split two movements toward the laptop into multiple events." :
    "The detector had to decide when movement began. Both versions split four gestures into multiple events.";
});

$("zoom").addEventListener("click",()=>{
  $("large").src=$("workspace").src;
  $("large").alt=$("workspace").alt;
  $("zoom-box").showModal();
});
$("share").addEventListener("click",()=>{
  $("copy").textContent="Copy";
  $("share-box").showModal();
});
$("copy").addEventListener("click",async()=>{
  try {
    await navigator.clipboard.writeText($("public-url").value);
    $("copy").textContent="Copied";
  } catch {
    $("public-url").select();
    $("copy").textContent="Selected";
  }
});
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click",ev=>{
    if (ev.target!==dialog) return;
    const r=dialog.getBoundingClientRect();
    if (ev.clientX<r.left || ev.clientX>r.right || ev.clientY<r.top || ev.clientY>r.bottom) dialog.close();
  });
}
$("download").addEventListener("click",()=>{ $("install").open=true; });
