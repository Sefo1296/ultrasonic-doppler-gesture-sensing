// A single stage retains the laptop, sound field and counts as the story advances.
const slides = [...document.querySelectorAll('section')];
const root = document.documentElement;
let index = -1, motion = !reduced.matches, presenter = null, toolTimer, lastTouch;
const fmt = i => String(i).padStart(2,'0');
const noMotion = () => !motion || document.hidden;
function animate(node, frames, duration=640, delay=0) {
  if(!noMotion()) return node.animate(frames,{duration,delay,fill:'backwards',easing:'cubic-bezier(.18,.74,.16,1)'});
}
function fit(){
  root.style.setProperty('--fit',Math.min(innerWidth/1600,innerHeight/900));
}
fit();
addEventListener('resize',fit);

// Each pair of paths shares the same number of control samples. Their coordinates
// interpolate continuously, including when the presenter reverses mid-transition.
const ctx=$('field').getContext('2d');
const rows=21, points=129;
let from, target, shown, frame, begin=0, atRest=true;
const makePoints=()=>new Float32Array(2*rows*points*2);
shown=makePoints();
let polarity=[-1,1];
function paths(scene) {
  const out=makePoints();
  let k=0;
  for(let side=0;side<2;side++)for(let band=0;band<rows;band++){
    const z=band/(rows-1), s=side?1:-1;
    for(let j=0;j<points;j++){
      const t=j/(points-1);
      let x=1600*t,y=980;
      if(scene===0 || scene===1){
        x=scene===0 ? 684+994*t : 652+1030*t;
        const offset=scene===0 ? 443:489;
        const blend=Math.min(1,t*3.1);
        y=offset + blend*(s*(180+105*z)*Math.sin(6.12*t+z*.92+.43*side) + (z-.5)*135);
      } else if(scene===2) {
        x=side ? 1001+613*t : 599-613*t;
        y=562 + (z-.5)*102 + s*46*Math.sin(t*9-z*2.8)*Math.sin(Math.PI*t);
      } else if(scene===3){
        x=96+735*t;
        const a=polarity[side];
        y=418+side*214 + Math.sin(t*(a>0 ? 48:22)+z*.95)*(39+16*z)*Math.pow(Math.sin(t*Math.PI),.45);
      } else if(scene===5) {
        x=100+t*1400;
        const v=side?.45:.65104;
        y=625 - (110-z*88)*Math.exp(-((t-v)**2)/.00083);
      } else if(scene===6){
        x=84+660*t;
        y=718+s*(32-z*30)*Math.sin(14*t+z)*Math.sin(Math.PI*t);
      } else if(scene===7) {
        x=741+t*100;
        y=599+(z-.5)*155*(1-t)+34*s*t+Math.sin(t*4.9)*23;
      } else if(scene===10) {
        x=748+t*860;
        y=529+s*77*Math.sin(8*t+2*z)+45*(z-.5);
      } else if(scene===12){
        x=1640*t-20;
        y=792+s*(95+75*z)*Math.sin(t*6.8+z+1.18)*(.31+.58*t)+(z-.5)*37;
      }
      out[k++]=x;out[k++]=y;
    }
  }
  return out;
}
const artAlpha=[.45,.25,.54,.88,0,.54,.42,.48,0,0,.29,0,.62];
let initialAlpha=0,alpha=0;
function soundField(i){
  from=shown.slice();
  target=paths(i);
  if(index<0 || !motion || !alpha) from=target;
  initialAlpha=alpha;
  begin=performance.now();
  atRest=false;
  paint(begin);
}
function paint(now){
  cancelAnimationFrame(frame);
  const u=noMotion() ? 1:Math.min(1,Math.max(0,(now-begin)/970));
  const e=1-(1-u)**4;
  const still=u>=1;
  alpha=initialAlpha+(artAlpha[index]-initialAlpha)*e;
  ctx.clearRect(0,0,1600,900);
  const style=getComputedStyle(root);
  if(alpha>.001) {
    let k=0;
    for(let side=0;side<2;side++){
      ctx.strokeStyle=style.getPropertyValue(side?'--copper':'--mint');
      ctx.lineWidth=index===3?1.75:1.27;
      for(let band=0;band<rows;band++){
        ctx.globalAlpha=alpha*(.4+band/34);
        ctx.beginPath();
        for(let j=0;j<points;j++){
          const x=shown[k]=from[k]+(target[k]-from[k])*e;k++;
          const y=shown[k]=from[k]+(target[k]-from[k])*e;k++;
          const drift=noMotion()||index===5 ? 0 : (index===3?3:7)*Math.sin(now*.0013+band*.125+j*.056+side*2.9);
          if(!j)ctx.moveTo(x,y+drift);else ctx.lineTo(x,y+drift);
        }
        ctx.stroke();
      }
    }
  }
  atRest=still;
  if(!noMotion() && (!still || (alpha && index!==5)))frame=requestAnimationFrame(paint);
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden) paint(performance.now())});

// Retain the original keyboard and speaker geometry as the illustration moves.
const poses={0:[637,169,1.56],1:[600,219,1.55],2:[460,222,1.12],10:[627,272,1.32]};
let later=[], pose=poses[0];
function displaySlide(i){
  if(slide===i)return;
  slide=i;
  wave(i);
  $('counter').textContent=fmt(i+1)+' / 04';
  $('slide-title').textContent=names[i];
  animate($('slide-title'),[{opacity:0},{opacity:1}],300);
}
function machine(){
  const visible=index in poses;
  pose=poses[index]||pose;
  const [x,y,k]=pose;
  $('machine').style.opacity=visible?'1':'0';
  $('machine').style.transform='translate('+x+'px,'+y+'px) scale('+k+')';
  $('palmMove').style.opacity=index===2?'0':'1';
  $('palmMove').style.transform='none';
  displaySlide(0);
  if(index===1)replay();
  if(index===10)edge(false);
}
function replay(){
  later.forEach(clearTimeout);later=[];
  const palm=$('palmMove');
  const stages=[
    [0,0,'Start at the center','The presenter starts on slide 1.',-38],
    [900,1,'Swipe right','Studio advances to slide 2.',104],
    [2680,1,'Return to center','Studio sees the leftward stroke and keeps slide 2 on screen.',-38],
    [4850,1,'Pause at the center','Eight quiet frames let Studio accept another command.',-38],
    [6820,2,'Swipe right again','The second outward swipe advances to slide 3.',104]
  ];
  function set(i){
    const [,n,title,copy,x]=stages[i];
    displaySlide(n);
    $('step-number').textContent=fmt(n+1);
    $('step-title').textContent=title;
    $('step-copy').textContent=copy;
    palm.style.transform='translateX('+x+'px) rotate('+(x<0?-8:12)+'deg)';
    animate($('step-title'),[{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'none'}],370);
  }
  if(!motion){
    set(4);
    $('step-copy').textContent='The return stroke leaves slide 2 in place. Swiping right after the pause brings up slide 3.';
    $('replay').hidden=true;
  }else{
    $('replay').hidden=false;
    set(0);
    stages.slice(1).forEach(([time],i)=>later.push(setTimeout(()=>set(i+1),time)));
  }
}
$('replay').onclick=replay;
function edge(outside){
  $('edge-toggle').setAttribute('aria-pressed',String(outside));
  $('edge-toggle').textContent=outside?'Return to the center':'Move past the speaker';
  $('region').textContent=outside?'25 cm right of center':'At the center';
  $('lhz').textContent=outside?'−18.06 Hz':'−7.47 Hz';
  $('rhz').textContent=outside?'−14.20 Hz':'+7.67 Hz';
  $('interpret').textContent=outside?'Both paths lengthen. Studio reads AWAY even though the hand moves right.':'The left path lengthens while the right path shortens. Studio reads RIGHT.';
  $('palmMove').style.transform=outside?'translateX(230px) rotate(8deg)':'translateX(-38px) rotate(-8deg)';
}
$('edge-toggle').onclick=()=>edge($('edge-toggle').getAttribute('aria-pressed')!=='true');
document.querySelectorAll('[data-sign]').forEach(b=>b.onclick=()=>{
  document.querySelectorAll('[data-sign]').forEach(other=>other.setAttribute('aria-pressed',String(other===b)));
  polarity=b.dataset.sign.split(',').map(Number);
  polarity.forEach((a,k)=>$('echo'+k).textContent=a>0?'rises':'falls');
  soundField(index);
});
function signed(v,places){return (v>0?'+':v<0?'−':'')+Math.abs(v).toFixed(places)}
$('shift').oninput=()=>{
  const f=Number($('shift').value),v=343*f/38000;
  $('shiftval').textContent=signed(f,0)+' Hz';
  $('velocity').textContent=signed(v,3);
  $('distance').textContent=signed(v*.8*100,2);
  $('shift').setAttribute('aria-valuetext',$('shiftval').textContent);
};
$('shift').oninput();

['Mic 2, 18.5 kHz','Mic 2, 19 kHz','Mic 3, 18.5 kHz','Mic 3, 19 kHz'].forEach(name=>{
  const line=document.createElement('div');
  line.innerHTML='<span>'+name+'</span>'+'<i></i>'.repeat(17);
  $('feature-rows').appendChild(line);
});
[0,1].forEach(n=>$('bar'+n).innerHTML='<i></i>'.repeat(27));
function chart(before){
  const show=index===8||index===9;
  $('score').classList.toggle('show',show);
  $('score').setAttribute('aria-hidden',String(!show));
  if(!show)return;
  results[index===8?'guided':'uncued'].forEach((count,i)=>{
    $('count'+i).textContent=count+' / 27';
    [...$('bar'+i).children].forEach((mark,n)=>{
      const filled=n<count;
      const changes=filled!==mark.classList.contains('filled');
      mark.classList.toggle('filled',filled);
      if(before!==8&&before!==9) animate(mark,[{transform:'scaleY(0)'},{transform:'none'}],470,130+n*14+i*120);
      else if(changes)animate(mark,[{transform:'none'},{transform:'scaleY(.15)'},{transform:'none'}],710,180);
    });
  });
}

// Slide navigation and presenter tools. No requests are needed while presenting.
function go(n,reset=false){
  n=Math.max(0,Math.min(slides.length-1,n));
  if(n===index&&!reset)return;
  later.forEach(clearTimeout);later=[];
  if($('popup').open)$('popup').close();
  const was=index, next=slides[n];
  const backwards=was>n;
  index=n;
  root.dataset.color=next.dataset.color||'paper';
  $('deck').dataset.i=n;
  slides.forEach((s,i)=>{
    s.getAnimations({subtree:true}).forEach(a=>a.cancel());
    s.classList.toggle('on',i===n);
    s.setAttribute('aria-hidden',String(i!==n));
    s.inert=i!==n;
  });
  if(was>=0&&was!==n&&!noMotion()){
    animate(slides[was],[{visibility:'visible',opacity:1},{visibility:'visible',opacity:0}],245);
  }
  [...next.children].filter(el=>el.tagName!=='ASIDE').forEach((el,k)=>{
    animate(el,[{opacity:0,transform:'translateY('+(backwards?-20:23)+'px)'},{opacity:1,transform:'none'}],590,was===-1?60*k:155+k*42);
  });
  if(n===7)document.querySelectorAll('#feature-rows i').forEach((v,k)=>animate(v,[{transform:'scaleX(0)'},{transform:'none'}],450,400+k*9));
  machine();chart(was);soundField(index);
  $('brand').textContent=n===0?'':'Doppler Studio';
  $('page').textContent=fmt(n+1)+' / '+slides.length;
  $('progress').value=n+1;
  $('back').disabled=!n;
  $('next').disabled=n===slides.length-1;
  $('announce').textContent='Slide '+(n+1)+' of '+slides.length+'. '+next.dataset.name;
  if(location.hash!=='#'+(n+1)) history.replaceState(null,'','#'+(n+1));
  updatePresenter();
}
function popup(contents,mode=''){
  $('popup').className=mode;
  $('inside').replaceChildren();
  if(typeof contents==='string')$('inside').innerHTML=contents;
  else $('inside').append(contents);
  $('toolbar').classList.remove('show');
  $('popup').showModal();
}
function notes(i){
  return '<h3>'+fmt(i+1)+'&ensp;'+slides[i].dataset.name+'</h3>'+slides[i].querySelector('aside').innerHTML;
}
$('notes').onclick=()=>popup(notes(index));
$('jump').onclick=()=>{
  popup('<h3>Slides</h3>'+slides.map((s,i)=>'<button aria-current="'+(i===index)+'">'+fmt(i+1)+'&emsp;'+s.dataset.name+'</button>').join('')+
    '<small>Arrows or Space to advance. Home and End jump to the first and last slides. F for full screen, N for notes, P for presenter, M for motion and G for this list.</small>');
  document.querySelectorAll('#inside button').forEach((b,i)=>b.onclick=()=>go(i,true));
};
$('dismiss').onclick=()=>$('popup').close();
$('popup').addEventListener('click',e=>{if(e.target===$('popup'))$('popup').close()});
document.querySelectorAll('.enlarge').forEach(b=>b.onclick=()=>popup(b.firstElementChild.cloneNode(),'picture'));
function updatePresenter(){
  if(!presenter || presenter.closed)return;
  const doc=presenter.document;
  doc.getElementById('current').innerHTML=notes(index);
  doc.getElementById('preview').textContent=slides[index+1]?'Next slide    '+slides[index+1].dataset.name:'End of presentation';
  doc.title='Slide '+(index+1)+' of '+slides.length+' — Speaker notes';
  doc.getElementById('previous').disabled=!index;
  doc.getElementById('advance').disabled=index===slides.length-1;
}
$('present').onclick=()=>{
  if(presenter&&!presenter.closed){presenter.focus();return}
  presenter=window.open('','_blank','popup,width=660,height=760');
  if(!presenter){$('notes').click();return}
  const doc=presenter.document;
  doc.open();
  doc.write('<!doctype html><html lang="en"><meta charset="utf-8"><title>Speaker notes</title><style>body{font:20px/1.5 Segoe UI,Arial,sans-serif;color:#163c32;background:#fbf7ec;padding:25px}h3{font:36px Georgia,serif;letter-spacing:-1px}cite{font-size:15px}#preview{color:#ac4218;margin:30px 0 17px}button{background:#174636;padding:10px 21px;color:white;font:17px Segoe UI,sans-serif;border:0;border-radius:8px;margin-right:8px;cursor:pointer}button:disabled{opacity:.4}#elapsed{float:right}</style><body><span id="elapsed">0:00</span>Speaker notes<main id="current"></main><div id="preview"></div><button id="previous">Previous</button><button id="advance">Next</button></body></html>');
  doc.close();
  doc.getElementById('previous').onclick=()=>go(index-1);
  doc.getElementById('advance').onclick=()=>go(index+1);
  doc.onkeydown=ev=>{
    if(['ArrowRight','PageDown',' '].includes(ev.key)){ev.preventDefault();go(index+1)}
    if(['ArrowLeft','PageUp'].includes(ev.key)){ev.preventDefault();go(index-1)}
  };
  const start=Date.now();
  presenter.setInterval(()=>{
    let t=Math.floor((Date.now()-start)/1000);
    doc.getElementById('elapsed').textContent=Math.floor(t/60)+':'+fmt(t%60);
  },1000);
  updatePresenter();
};
addEventListener('pagehide',()=>{if(presenter&&!presenter.closed)presenter.close()});
$('back').onclick=()=>go(index-1);
$('next').onclick=()=>go(index+1);
$('full').onclick=async()=>{
  try{
    if(document.fullscreenElement)await document.exitFullscreen();
    else await root.requestFullscreen();
  } catch {popup('<h3>Full screen</h3><p>Use the browser’s full screen command. On Windows, press F11.</p>')}
};
document.addEventListener('fullscreenchange',()=>{$('full').textContent=document.fullscreenElement?'Exit full screen':'Full screen';fit()});
function setMotion(value) {
  motion=value;
  root.classList.toggle('still',!motion);
  $('motion').setAttribute('aria-pressed',String(motion));
  if(!motion) document.getAnimations().forEach(a=>a.cancel());
  if(index>=0)go(index,true);
}
$('motion').onclick=()=>setMotion(!motion);
reduced.addEventListener('change',()=>setMotion(!reduced.matches));
document.addEventListener('keydown',ev=>{
  if(ev.ctrlKey||ev.metaKey||ev.altKey||$('popup').open)return;
  if(ev.target.tagName==='INPUT'){
    if(ev.key==='Escape')ev.target.blur();
    if(!['PageDown','PageUp'].includes(ev.key))return;
  }
  if(ev.key===' '&&ev.target.closest('button,a')&&ev.target.matches(':focus-visible'))return;
  const key=ev.key.toLowerCase();
  const controls={n:'notes',g:'jump',f:'full',m:'motion',p:'present'};
  if(controls[key]){ev.preventDefault();if(!ev.repeat)$(controls[key]).click();return}
  if(['arrowright','arrowdown','pagedown',' '].includes(key)){ev.preventDefault();go(index+(ev.shiftKey?-1:1))}
  else if(['arrowleft','arrowup','pageup','backspace'].includes(key)){ev.preventDefault();go(index-1)}
  else if(key==='home'||key==='end'){ev.preventDefault();go(key==='home'?0:slides.length-1)}
});
function showTools(){
  clearTimeout(toolTimer);
  $('toolbar').classList.add('show');
  toolTimer=setTimeout(()=>{$('toolbar').classList.remove('show')},1900);
}
document.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')showTools()});
$('toolbar').addEventListener('click',e=>{if(e.detail>0)e.target.blur()});
$('deck').addEventListener('pointerdown',ev=>{
  if(ev.target.closest('button,a,input,label'))return;
  lastTouch={x:ev.clientX,y:ev.clientY};
});
$('deck').addEventListener('pointercancel',()=>lastTouch=null);
$('deck').addEventListener('pointerup',ev=>{
  const start=lastTouch;lastTouch=null;
  if(!start||ev.target.closest('button,a,input,label'))return;
  const dx=ev.clientX-start.x,dy=ev.clientY-start.y;
  if(Math.abs(dx)>42 && Math.abs(dx)>Math.abs(dy)*1.2){go(index+(dx<0?1:-1));return}
  if(Math.abs(dx)+Math.abs(dy)>14 || getSelection().toString())return;
  if(ev.clientY>innerHeight*.87){showTools();return}
  go(index+(ev.clientX<innerWidth*.22?-1:1));
});
function byHash(){go((parseInt(location.hash.slice(1),10)||1)-1)}
addEventListener('hashchange',byHash);
setMotion(motion);
byHash();
showTools();
