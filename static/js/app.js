(function(){
const csrf=()=>document.cookie.split('; ').find(c=>c.startsWith('csrftoken='))?.split('=')[1]||document.querySelector('[name=csrfmiddlewaretoken]')?.value||'';
async function post(url,body,json){
  const opt={method:'POST',headers:{'X-CSRFToken':csrf()}};
  if(json){opt.headers['Content-Type']='application/json';opt.body=JSON.stringify(body)}else{opt.body=new URLSearchParams(body)}
  const r=await fetch(url,opt);let d={};try{d=await r.json()}catch(e){}
  if(!r.ok&&!d.error)d.error='Something went wrong ('+r.status+').';return d;
}
window.FS={post,csrf};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
window.FS.esc=esc;

// sidebar + theme
document.getElementById('menu')?.addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));
document.getElementById('theme')?.addEventListener('click',()=>{
  const t=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=t;localStorage.setItem('fs-theme',t);
});

// bookmarks
document.querySelectorAll('[data-bm]').forEach(b=>b.addEventListener('click',async()=>{
  const d=await post(b.dataset.url,{kind:b.dataset.bm,id:b.dataset.id});
  if(d.error){alert(d.error);return}b.classList.toggle('on',d.saved);b.textContent=d.saved?'★ Saved':'☆ Save';
}));

// reactions
document.querySelectorAll('[data-rx]').forEach(b=>b.addEventListener('click',async()=>{
  const d=await post(b.dataset.url,{kind:b.dataset.rx,target:b.dataset.target,id:b.dataset.id});
  if(d.error){alert(d.error);return}b.classList.toggle('on',d.on);b.querySelector('b').textContent=d.count;
}));

// reply toggles
document.querySelectorAll('[data-reply]').forEach(b=>b.addEventListener('click',()=>document.getElementById('reply-'+b.dataset.reply).classList.toggle('hidden')));

// text to speech
window.speak=function(text,rate,btn){
  if(!('speechSynthesis' in window)){alert('Your browser does not support text-to-speech. Try Chrome or Edge.');return}
  speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(text);u.lang='en-US';u.rate=rate||1;
  u.onend=()=>btn&&(btn.disabled=false);if(btn)btn.disabled=true;speechSynthesis.speak(u);
};
document.querySelectorAll('[data-speak]').forEach(b=>b.addEventListener('click',()=>speak(document.getElementById(b.dataset.speak).textContent,parseFloat(b.dataset.rate||1),b)));
document.querySelectorAll('[data-stop]').forEach(b=>b.addEventListener('click',()=>speechSynthesis.cancel()));

// feedback renderer (writing + speaking + assistant)
window.renderFeedback=function(el,f){
  let h='<div class="fb">';
  if(f.score!=null)h+=`<div class="row"><div class="ring" style="--p:${f.score}"><span>${f.score}</span></div><div><h2 style="margin:0">Your score</h2><p class="muted" style="margin:4px 0">${esc(f.summary)}</p></div></div>`;
  else if(f.summary)h+=`<p>${esc(f.summary)}</p>`;
  if(f.corrected)h+=`<h3>✅ Corrected</h3><p>${esc(f.corrected)}</p>`;
  if(f.improved)h+=`<h3>✨ More natural</h3><p>${esc(f.improved)}</p>`;
  if(f.mistakes&&f.mistakes.length){h+='<h3>🔍 Mistakes explained</h3><ul>'+f.mistakes.map(m=>`<li><del>${esc(m.original)}</del> → <b>${esc(m.fix)}</b><br><span class="muted small">${esc(m.explanation)}</span></li>`).join('')+'</ul>'}
  if(f.tips&&f.tips.length){h+='<h3>💡 Tips</h3><ul>'+f.tips.map(t=>`<li>${esc(t)}</li>`).join('')+'</ul>'}
  el.innerHTML=h+'</div>';el.classList.remove('hidden');el.scrollIntoView({behavior:'smooth',block:'nearest'});
};

// writing practice / assistant
const wf=document.getElementById('write-form');
if(wf){
  const ta=document.getElementById('write-text'),out=document.getElementById('write-out'),cnt=document.getElementById('wc'),btn=document.getElementById('write-go');
  ta.addEventListener('input',()=>cnt.textContent=(ta.value.trim().match(/\S+/g)||[]).length);
  const run=async task=>{
    btn&&(btn.disabled=true);out.classList.remove('hidden');out.innerHTML='<p class="muted">⏳ Spark is reading your text…</p>';
    const url=wf.dataset.url;const body={text:ta.value,task:task||'feedback'};if(wf.dataset.prompt)body.prompt_id=wf.dataset.prompt;
    const d=await post(url,body,true);btn&&(btn.disabled=false);
    if(d.error)out.innerHTML='<div class="msg error">'+esc(d.error)+'</div>';else renderFeedback(out,d.feedback);
  };
  wf.addEventListener('submit',e=>{e.preventDefault();run(document.getElementById('task')?.value)});
  document.querySelectorAll('[data-task]').forEach(b=>b.addEventListener('click',()=>run(b.dataset.task)));
}

// speaking practice
const sp=document.getElementById('speak-form');
if(sp){
  const ta=document.getElementById('transcript'),out=document.getElementById('speak-out'),rec=document.getElementById('rec'),st=document.getElementById('rec-state');
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;let r=null,on=false,base='';
  if(!SR){st.textContent='Voice recognition is not supported in this browser (use Chrome or Edge) — type what you would say instead.';rec.disabled=true}
  else{r=new SR();r.lang='en-US';r.interimResults=true;r.continuous=true;
    r.onresult=e=>{let t='';for(let i=0;i<e.results.length;i++)t+=e.results[i][0].transcript;ta.value=(base+' '+t).trim()};
    r.onerror=e=>{st.textContent='Microphone problem: '+e.error+'. You can type instead.';on=false;rec.textContent='🎤 Start recording'};
    r.onend=()=>{on=false;rec.textContent='🎤 Start recording';st.textContent=''};
    rec.addEventListener('click',()=>{if(on){r.stop();return}base=ta.value;try{r.start();on=true;rec.textContent='⏹ Stop';st.textContent='Listening…'}catch(e){}})}
  sp.addEventListener('submit',async e=>{e.preventDefault();if(on)r.stop();const b=sp.querySelector('button[type=submit]');b.disabled=true;
    out.classList.remove('hidden');out.innerHTML='<p class="muted">⏳ Analysing your speech…</p>';
    const d=await post(sp.dataset.url,{transcript:ta.value},true);b.disabled=false;
    if(d.error)out.innerHTML='<div class="msg error">'+esc(d.error)+'</div>';else renderFeedback(out,d.feedback)});
}

// chat
const cf=document.getElementById('chat-form');
if(cf){
  const box=document.getElementById('chat-box'),inp=document.getElementById('chat-input');box.scrollTop=box.scrollHeight;
  const add=(role,t)=>{const d=document.createElement('div');d.className='bub '+role;d.textContent=t;box.appendChild(d);box.scrollTop=box.scrollHeight;return d};
  cf.addEventListener('submit',async e=>{e.preventDefault();const t=inp.value.trim();if(!t)return;inp.value='';add('user',t);
    const w=add('model','…');cf.querySelector('button').disabled=true;const d=await post(cf.dataset.url,{message:t},true);cf.querySelector('button').disabled=false;
    if(d.error){w.textContent='⚠️ '+d.error;w.style.background='#fee2e2';w.style.color='#7f1d1d'}else{w.textContent=d.reply}box.scrollTop=box.scrollHeight;inp.focus()});
  inp.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();cf.requestSubmit()}});
}

// flashcards
const fc=document.getElementById('cards-data');
if(fc){
  const cards=JSON.parse(fc.textContent);let i=0,flipped=false,seen=0;
  const card=document.getElementById('card'),area=document.getElementById('review-area'),done=document.getElementById('review-done');
  const show=()=>{if(i>=cards.length){area.classList.add('hidden');done.classList.remove('hidden');document.getElementById('done-n').textContent=seen;return}
    const c=cards[i];card.classList.remove('flip');flipped=false;document.getElementById('c-word').textContent=c.word;document.getElementById('c-pos').textContent=c.pos||'';
    document.getElementById('c-def').textContent=c.definition;document.getElementById('c-ex').textContent=c.example?'“'+c.example+'”':'';
    document.getElementById('c-prog').textContent=(i+1)+' / '+cards.length;document.getElementById('grades').classList.add('hidden')};
  card?.addEventListener('click',()=>{card.classList.toggle('flip');flipped=true;document.getElementById('grades').classList.remove('hidden')});
  document.getElementById('c-say')?.addEventListener('click',e=>{e.stopPropagation();speak(cards[i].word,.9)});
  document.querySelectorAll('[data-grade]').forEach(b=>b.addEventListener('click',async()=>{
    const d=await post(b.dataset.url,{id:cards[i].id,grade:b.dataset.grade});if(d.error){alert(d.error);return}seen++;i++;show()}));
  if(cards.length)show();
}
// vocab add buttons
document.querySelectorAll('[data-addword]').forEach(b=>b.addEventListener('click',async()=>{
  const d=await post(b.dataset.url,{id:b.dataset.addword});if(d.error){alert(d.error);return}b.textContent='✓ In my deck';b.disabled=true}));
document.getElementById('custom-word')?.addEventListener('submit',async e=>{e.preventDefault();const f=e.target;
  const d=await post(f.dataset.url,{word:f.word.value,definition:f.definition.value,example:f.example.value});
  if(d.error){alert(d.error);return}location.reload()});

// article word lookup
const ab=document.getElementById('article-body');
if(ab){
  ab.querySelectorAll('p').forEach(p=>{p.innerHTML=p.textContent.split(/(\s+)/).map(t=>/^[A-Za-z']{3,}[.,;:!?]?$/.test(t)?'<span class="w">'+esc(t)+'</span>':esc(t)).join('')});
  const pop=document.getElementById('popup');
  ab.addEventListener('click',async e=>{const s=e.target.closest('.w');if(!s)return;const w=s.textContent.replace(/[^A-Za-z]/g,'');
    pop.style.display='block';pop.innerHTML='<b>'+esc(w)+'</b><p class="muted">Looking up…</p>';
    const d=await (await fetch(ab.dataset.lookup+'?w='+encodeURIComponent(w))).json();
    if(!d.found){pop.innerHTML='<b>'+esc(w)+'</b><p class="muted">'+esc(d.note||'No definition found.')+'</p><button class="btn sm ghost" id="pc">Close</button>';document.getElementById('pc').onclick=()=>pop.style.display='none';return}
    pop.innerHTML='<b>'+esc(d.word)+'</b> '+(d.ai?'<span class="badge">AI</span>':'')+'<p>'+esc(d.definition)+'</p><p class="muted small">'+esc(d.example)+'</p><div class="row"><button class="btn sm" id="ps">'+(d.saved?'✓ Saved':'Save word')+'</button><button class="btn sm ghost" id="pc">Close</button></div>';
    document.getElementById('pc').onclick=()=>pop.style.display='none';
    document.getElementById('ps').onclick=async ev=>{if(d.saved)return;let r;
      if(d.id)r=await post(ab.dataset.add,{id:d.id});else r=await post(ab.dataset.custom,{word:d.word,definition:d.definition,example:d.example});
      if(r.error){alert(r.error);return}ev.target.textContent='✓ Saved';d.saved=true};
  });
}

// plan checkboxes
document.querySelectorAll('[data-task-key]').forEach(c=>c.addEventListener('change',async()=>{
  const d=await post(c.dataset.url,{key:c.dataset.taskKey});if(d.error){alert(d.error);c.checked=!c.checked}else c.closest('li').style.opacity=d.done?.55:1}));
})();
