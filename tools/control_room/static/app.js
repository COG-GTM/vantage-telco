'use strict';
const $ = id => document.getElementById(id);
const states = ['To Do','In Progress','In Review','Verified','Merged'];
let snapshot, activeKind='rule', showResolved=false, activityLimit=12, refreshing=false;
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const date = at => new Date(at).toLocaleString('en-GB',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false,timeZone:'UTC'})+' UTC';
const time = at => new Date(at).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false,timeZone:'UTC'});
function tick(){if(!snapshot)return;const sec=Math.max(0,Math.floor((Date.now()-Date.parse(snapshot.go))/1000)), days=Math.floor(sec/86400);$('elapsed').textContent=(days?days+'d ':'')+[Math.floor(sec/3600)%24,Math.floor(sec/60)%60,sec%60].map(v=>String(v).padStart(2,'0')).join(':');}
function chart(){
  const h=snapshot.history,w=760,height=190,left=25,right=15,top=19,bottom=29;
  const start=Date.parse(snapshot.go),end=Math.max(start+1000,Date.parse(snapshot.now));
  const x=at=>left+(Date.parse(at)-start)/(end-start)*(w-left-right),y=v=>height-bottom-v/6*(height-top-bottom);
  let svg=`<svg viewBox="0 0 ${w} ${height}" role="img" aria-label="Cumulative flow: ${h.length} recorded state snapshots. ${states.map(s=>`${s}: ${h.at(-1).counts[s]}`).join(', ')}. Target six rule stories.">`;
  for(const n of [0,2,4,6])svg+=`<line class="gridline" x1="${left}" x2="${w-right}" y1="${y(n)}" y2="${y(n)}"/><text x="6" y="${y(n)+3}">${n}</text>`;
  // The final horizontal segment holds the last known state; no observation
  // or event is fabricated at 'now'. Dots mark real state-event timestamps.
  for(let layer=4;layer>=0;layer--){
    const below=p=>states.slice(layer+1).reduce((n,s)=>n+p.counts[s],0);
    let upper=[],lower=[];
    h.forEach((p,i)=>{const xx=x(p.at),lo=below(p),hi=lo+p.counts[states[layer]];if(i){const prev=h[i-1],pl=below(prev);upper.push(`${xx},${y(pl+prev.counts[states[layer]])}`);lower.push(`${xx},${y(pl)}`);}upper.push(`${xx},${y(hi)}`);lower.push(`${xx},${y(lo)}`);});
    const last=h.at(-1),lastBelow=below(last);upper.push(`${w-right},${y(lastBelow+last.counts[states[layer]])}`);lower.push(`${w-right},${y(lastBelow)}`);
    svg+=`<polygon class="area${layer}" points="${upper.concat(lower.reverse()).join(' ')}"/>`;
  }
  svg+=`<line class="target" x1="${left}" x2="${w-right}" y1="${y(6)}" y2="${y(6)}"/><text class="target-label" x="${w-right}" text-anchor="end" y="${y(6)-8}">Target 6</text>`;
  h.forEach(p=>{svg+=`<circle class="point" cx="${x(p.at)}" cy="${y(6)}" r="3.4" tabindex="0"><title>${esc(date(p.at))}: ${esc(states.map(s=>s+' '+p.counts[s]).join(' · '))}</title></circle>`;});
  svg+=`<text x="${left}" y="${height-7}">${time(snapshot.go)} · Go</text><text x="${w-right}" text-anchor="end" y="${height-7}">${time(snapshot.now)} · Now</text></svg>`;
  $('chart').innerHTML=svg;
  $('history-note').textContent=`${h.length} recorded state snapshot${h.length===1?'':'s'} · last state held forward`;
}
function renderStories(){
  if(!snapshot)return;
  const query=$('search').value.trim().toLowerCase(), state=$('state-filter').value;
  const stories=snapshot.stories.filter(s=>s.kind===activeKind&&(!state||s.state===state)&&(!query||`${s.title} ${s.spec||''}`.toLowerCase().includes(query)));
  $('verify-note').hidden=activeKind!=='verify';
  $('story-grid').setAttribute('aria-labelledby',activeKind==='rule'?'rules-tab':'verify-tab');
  $('story-grid').innerHTML=stories.map(s=>{
    const i=snapshot.stories.findIndex(v=>v.id===s.id),a=s.auditor;
    const link=(url,label)=>url?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`:`<span class="pending">${label} not linked</span>`;
    return `<article class="story-card"><div class="card-top"><span class="story-number">${s.kind==='rule'?'RULE':'VERIFY'} ${String(s.kind==='rule'?i+1:i-5).padStart(2,'0')}</span><span class="status state${states.indexOf(s.state)}">${esc(s.state)}</span></div><h3>${esc(s.title)}</h3><p class="spec${s.spec?'':' missing'}">${s.spec?esc(s.spec):'Spec not recorded. Awaiting discovery.'}</p>${s.blocked_finance?'<span class="finance">Blocked on Finance</span>':''}<div class="card-links">${link(s.session_url,'Child session')}${link(s.pr_url,'Pull request')}</div><div class="auditor"><span>Parity Auditor</span><strong>${a?`${a.differing}/${a.total} differing`:'Not yet measured'}</strong></div>${a?`<details class="audit-detail"><summary>${esc(a.branch)} · ${a.regressions} regressions</summary><p>Measured ${esc(date(s.auditor_at))}</p><p>${esc(a.details||'No additional notes recorded.')}</p></details>`:''}</article>`;
  }).join('')||'<p class="no-results">No stories match these filters.</p>';
}
function renderDecisions(){
  const open=snapshot.decisions.filter(d=>d.status==='open');$('decision-count').textContent=open.length;
  const ds=snapshot.decisions.filter(d=>showResolved||d.status==='open');
  $('decisions').innerHTML=ds.length?ds.map(d=>`<article class="decision"><h3>${esc(d.title)}</h3><p>${esc(d.details)}</p><p class="waiting">${d.status==='open'?'Waiting on: '+esc(d.waiting_on||'not specified'):'Resolved · '+esc(date(d.at))}</p></article>`).join(''):'<div class="empty-state"><span class="empty-icon" aria-hidden="true">✓</span><strong>No open decisions recorded</strong><p>When a rule needs a ruling, its owner and dependency will appear here.</p></div>';
  $('resolved-toggle').textContent=showResolved?'Hide resolved decisions':`Show resolved decisions (${snapshot.decisions.length-open.length})`;
  $('resolved-toggle').setAttribute('aria-expanded',showResolved);
}
function renderActivity(){
  $('event-count').textContent=`${snapshot.event_count} stored events`;
  $('activity').innerHTML=snapshot.activity.slice(0,activityLimit).map(a=>`<li><time datetime="${esc(a.at)}" title="Received ${esc(date(a.recorded_at))}">${esc(date(a.at))}</time><p><span class="activity-dot" aria-hidden="true"></span>${esc(a.message)}</p></li>`).join('');
  $('more-activity').hidden=snapshot.activity.length<=activityLimit;
}
function render(){
  const s=snapshot.scoreboard;$('merged').textContent=s.merged;
  $('outcome-caption').textContent=s.merged===6?'All six rule stories are merged.':`${6-s.merged} rule stories still to cross the line.`;
  $('milestones').innerHTML=snapshot.stories.filter(s=>s.kind==='rule').map(s=>`<span class="${s.state==='Merged'?'done':''}" title="${esc(s.title)}: ${esc(s.state)}"></span>`).join('');
  $('scoreboard').innerHTML=[['Specs',s.specs],['PRs',s.prs],['Verified',s.verified],['Merged',s.merged],['Differing',s.differing]].map(([label,n])=>`<div><span>${label}</span><strong>${n??'—'}<small> / ${label==='Differing'?(s.total??'—'):6}</small></strong></div>`).join('');
  $('scoreboard').title=`Specs ${s.specs}/6 | PRs ${s.prs}/6 | Verified ${s.verified}/6 | Merged ${s.merged}/6 | Differing ${s.differing??'—'}/${s.total??'—'}`;
  $('scoreboard').setAttribute('aria-label',$('scoreboard').title);
  if(s.at)$('scoreboard').lastChild.title='Latest recorded overall parity: '+date(s.at);
  tick();chart();renderStories();renderDecisions();renderActivity();
}
async function refresh(manual=false){
  if(refreshing)return;refreshing=true;if(manual)$('refresh').disabled=true;
  try{const response=await fetch('/api/snapshot',{cache:'no-store'});if(!response.ok)throw new Error(`HTTP ${response.status}`);snapshot=await response.json();render();$('error').hidden=true;$('connection').textContent='Live · '+time(snapshot.last_recorded_at)+' UTC';$('connection').className='live';}
  catch(e){$('error').hidden=false;$('error').textContent='The event store could not be refreshed. Displayed data may be stale. '+e.message;$('connection').textContent='Connection interrupted';$('connection').className='';}
  finally{refreshing=false;$('refresh').disabled=false;}
}
$('legend').innerHTML=states.map((s,i)=>`<span><i class="swatch s${i}"></i>${s}</span>`).join('');
for(const [id,kind] of [['rules-tab','rule'],['verify-tab','verify']])$(id).addEventListener('click',()=>{activeKind=kind;for(const [other,k] of [['rules-tab','rule'],['verify-tab','verify']]){$(other).classList.toggle('active',k===kind);$(other).setAttribute('aria-selected',k===kind);}renderStories();});
$('search').addEventListener('input',renderStories);$('state-filter').addEventListener('change',renderStories);
$('resolved-toggle').addEventListener('click',()=>{showResolved=!showResolved;renderDecisions();});
$('more-activity').addEventListener('click',()=>{activityLimit+=30;renderActivity();});
$('refresh').addEventListener('click',()=>refresh(true));
$('api-button').addEventListener('click',()=>$('api-dialog').showModal());$('close-api').addEventListener('click',()=>$('api-dialog').close());
refresh();setInterval(()=>refresh(),5000);setInterval(tick,1000);
