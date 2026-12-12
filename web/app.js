const $ = s => document.querySelector(s)
const view = $('#view'), form = $('#composer'), input = $('textarea'), actor = $('#actor')
const esc = v => String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const label = s => esc(s).replaceAll('_',' ')
const badge = s => `<span class="badge">${label(s)}</span>`
const list = items => '<ul>'+items.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>'
const details = (title,obj) => `<details><summary>${esc(title)}</summary><pre>${esc(typeof obj==='string'?obj:JSON.stringify(obj,null,2))}</pre></details>`
const icons = {folder:'M3 6h7l2 2h9v12H3z',ticket:'M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4z M15 5v14',send:'M12 20V4m-7 7 7-7 7 7',chart:'M4 19V5m0 14h16M8 15v-4m5 4V6m5 9V9',spark:'M10 3Q10 12 2 12Q10 12 10 21Q10 12 18 12Q10 12 10 3M19 2v6m-3-3h6'}
function drawIcons(){
  document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[el.dataset.icon]}"/></svg>`)
}
let cases=[], current=null, page='new', tab='Conversation', busy=false, search=''
const drafts = new Map()
const examples = ['The collection dashboard is showing incorrect numbers.','We need AI to improve agent productivity.']
actor.value=localStorage.getItem('demoActor')||'Sam'
actor.onchange=()=>{ localStorage.setItem('demoActor',actor.value.trim()); if(current) renderCase() }
async function api(url,data){
  const res=await fetch(url,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  const result=await res.json()
  if(!res.ok) throw Error((typeof result.detail==='string'?result.detail:'Check your input.')+(res.status===409?' Refresh this case.':''))
  return result
}
async function work(fn){
  if(busy)return
  busy=true
  const notice=$('#notice')
  notice.textContent='Working...'
  $('main').setAttribute('aria-busy','true')
  try{await fn();notice.textContent=current?.assessment_error||''}
  catch(e){notice.textContent=e.message}
  finally{busy=false;$('main').setAttribute('aria-busy','false')}
}
function sidebar(){
  $('#count').textContent=cases.length
  $('#recent').innerHTML=cases.slice(0,12).map(c=>`<button data-go="${c.id}" title="${esc(c.report)}">${esc(c.report)}</button>`).join('')||'<p>No cases yet</p>'
  document.querySelectorAll('[data-go]').forEach(b=>b.classList.toggle('selected',b.dataset.go===page && page!=='new'))
}
function welcome(){
  view.innerHTML=`<div class="hero"><svg viewBox="0 0 300 300" aria-hidden="true"><g fill="none" stroke="#9aba99">
  ${[45,67,90,114,140].map(r=>`<circle cx="150" cy="150" r="${r}"/>`).join('')}
  <path d="M10 150h280M150 10v280M51 51l198 198M51 249 249 51" stroke-dasharray="3 5"/></g>
  <g fill="#305843"><circle cx="150" cy="150" r="35"/><circle cx="86" cy="86" r="7"/><circle cx="263" cy="150" r="6"/></g>
  <circle cx="103" cy="197" r="9" fill="#99cd59"/><path d="m136 150 10 10 19-21" fill="none" stroke="#c5f18b" stroke-width="5" stroke-linecap="round"/></svg>
  <div class="eyebrow">Product &amp; engineering agent</div><h1>What needs attention?</h1><p>Describe what happened or what you want to improve. The agent will ask for missing details and investigate where it can.</p></div>
  <h3>Try a sample case</h3><div class="grid">${examples.map((x,i)=>`<button class="card" data-example="${i}"><i data-icon="${i?'spark':'chart'}"></i><b>${i?'Explore a product idea':'Investigate a bug'} &nearr;</b><span>${x}</span></button>`).join('')}</div>`
  drawIcons()
}
function caseRows(){
  const rows=cases.filter(c=>(c.report+' '+c.requester+' '+c.next_step).toLowerCase().includes(search.toLowerCase()))
  $('#rows').innerHTML=rows.map(c=>`<button class="item" data-go="${c.id}"><span>${esc(c.report)}<br><small>${esc(c.requester)} &middot; v${c.version}</small></span>${badge(c.next_step)}</button>`).join('')||'<p class="empty">No matching cases.</p>'
}
function ticket(t){
  return `<article>${badge(t.status)}<h3>${esc(t.title)}</h3><small>Revision ${t.revision} &middot; ${esc(t.id.slice(-8))}</small><p>${esc(t.description)}</p>${list(t.acceptance_criteria)}${t.report?`<button data-go="${t.case_id}">Open case &rarr; ${esc(t.report.slice(0,60))}</button>`:''}</article>`
}
function timeline(e){
  let extra=''
  if(e.investigation){
    const f=e.investigation
    extra=details('Ledger evidence',f)
  }
  if(e.resolution){
    const r=e.resolution
    extra=r.attempts.map(a=>`<details><summary>${esc(a.candidate)} &middot; ${a.error?'Error':a.passed?'Passed':'Failed'}</summary>${esc(a.hypothesis)}<pre>${esc(JSON.stringify(a,null,2))}</pre></details>`).join('')
    if(r.patch)extra+=details('Proposed patch',r.patch)
  }
  if(e.assessment)extra=details('Assessment details',e.assessment)
  if(e.prd)extra='<button data-tab="Requirements">Review requirements &rarr;</button>'
  if(e.approval)extra=e.approval.tickets.map(ticket).join('')
  return `<article class="${e.kind}"><small>${esc(e.actor)} &middot; ${label(e.kind)} &middot; v${e.version} &middot; ${esc(e.created_at)} UTC</small><p>${esc(e.text)}</p>${extra}</article>`
}
function requirements(){
  const docs=current.events.filter(e=>e.prd).reverse()
  if(!docs.length)return '<p>No PRD yet. Continue the conversation to clarify the problem and outcome.</p>'
  const e=docs[0], d=e.prd, latest=current.events.at(-1)
  const canReview=actor.value.trim()===current.requester && latest===e
  const conflicts=Object.entries(d.conflicts).map(([field,opts])=>`<form class="conflict" data-field="${esc(field)}"><b>Conflicting ${esc(field)}</b>
    ${Object.entries(opts).map(([value,versions])=>`<div>${esc(value)} &middot; ${versions.map(v=>esc(current.events[v-1].actor)+' (v'+v+')').join(', ')}</div>`).join('')}
    ${canReview?`<select name="value" aria-label="Agreed value" required><option value="">Choose an agreed value</option>${Object.keys(opts).map(x=>`<option>${esc(x)}</option>`).join('')}</select><input required maxlength="8000" name="reason" placeholder="Why was this agreed?" aria-label="Decision reason"><button class="solid">Resolve conflict</button>`:''}</form>`).join('')
  return `<article><div class="row"><h2>Product requirements &middot; R${d.revision}</h2>${badge(current.next_step)}</div>
    ${conflicts}${list(d.open_questions)}<h3>Problem</h3>${esc(d.problem||d.request)}<p>Users &middot; ${esc(d.users.join(', '))}</p>
    <p>Baseline <b>${esc(d.baseline||'Pending')}</b> &rarr; Target <b>${esc(d.target||'Pending')}</b></p>
    <h3>Proposed solution</h3>${esc(d.proposed_solution)}
    ${[['Acceptance criteria',d.acceptance_criteria],['Alternatives',d.alternatives],['Dependencies to verify',d.dependencies_to_verify],['Edge cases',d.edge_cases]].map(([k,v])=>'<h3>'+k+'</h3>'+list(v)).join('')}
    ${details('Source messages',d.sources)}${details('Agreed decisions',d.decisions)}
    ${canReview&&current.next_step==='await_approval'?`<button class="solid" id="approve">Approve R${d.revision} and create tickets</button>`:''}
    ${latest===e&&!canReview?`<p>Review belongs to ${esc(current.requester)}.</p>`:''}</article>
    ${docs.slice(1).map(x=>details('Previous revision '+x.prd.revision,x.prd)).join('')}`
}
function renderCase(){
  const tabs=['Conversation','Requirements','Activity']
  view.innerHTML=`<div class="row"><h2>Case #${current.id.slice(0,8)}</h2>${badge(current.category)}${badge(current.next_step)}<button data-go="${current.id}">Refresh</button></div>
    <div class="tabs">${tabs.map(t=>`<button class="${t===tab?'active':''}" data-tab="${t}">${t}</button>`).join('')}</div>
    ${tab==='Requirements'?requirements():tab==='Activity'?current.events.slice().reverse().map(e=>details('v'+e.version+' '+e.kind+' / '+e.actor+' / '+e.created_at+' UTC',e)).join(''):current.events.map(timeline).join('')}
    ${current.next_step==='assess'||current.next_step==='propose_fix'?'<button class="solid" id="retry">Retry assessment</button>':''}`
  form.hidden=tab!=='Conversation'
}
function showCase(c,selected='Conversation'){
  current=c;page=c.id;tab=selected
  $('#crumb').textContent='Case #'+page.slice(0,8)
  input.placeholder='Add context or share a stakeholder requirement...'
  renderCase()
  if(tab==='Conversation')$('main').scrollTop=$('main').scrollHeight
}
async function go(dest){
  drafts.set(page,input.value)
  const rows=await api('/cases')
  const data=dest==='tickets'?await api('/tickets'):['new','cases'].includes(dest)?null:await api('/cases/'+dest)
  cases=rows;page=dest;current=null;input.value=drafts.get(dest)||''
  form.hidden=dest!=='new'
  $('main').scrollTop=0
  if(dest==='new'){
    $('#crumb').textContent='New case';input.placeholder='Describe an issue or share a feature idea...';welcome()
  }else if(dest==='cases'){
    $('#crumb').textContent='Cases'
    view.innerHTML='<h1>All cases</h1><input id="search" aria-label="Search cases" placeholder="Search cases or requesters"><div id="rows"></div>'
    search='';$('#search').oninput=e=>{search=e.target.value;caseRows()};caseRows()
  }else if(dest==='tickets'){
    $('#crumb').textContent='Tickets'
    view.innerHTML='<h1>Engineering tickets</h1><p>Open work from approved revisions &middot; '+data.length+'</p><div class="grid">'+(data.map(ticket).join('')||'<p>Approve a PRD to create tickets.</p>')+'</div>'
  }else showCase(data)
  sidebar()
}
function action(route,extra={}){
  work(async()=>{
    if(!actor.value.trim())throw Error('Enter a demo identity in the sidebar.')
    const body={actor:actor.value.trim(),...extra}
    if(current)body.version=current.version
    const c=await api((current?'/cases/'+current.id:'')+'/'+route,route==='assess'?{}:body)
    if(route==='chat'){input.value='';drafts.delete(page)}
    showCase(c,route==='resolve-conflict'?'Requirements':'Conversation')
    cases=await api('/cases');sidebar()
  })
}
form.onsubmit=e=>{e.preventDefault();if(input.value.trim())action('chat',{text:input.value.trim()})}
input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit()}}
view.onsubmit=e=>{
  e.preventDefault()
  const data=Object.fromEntries(new FormData(e.target))
  action('resolve-conflict',{...data,field:e.target.dataset.field})
}
document.onclick=e=>{
  const b=e.target.closest('button')
  if(b?.id==='menu'){document.body.classList.toggle('open');return}
  if(!e.target.closest('aside')||b?.dataset.go)document.body.classList.remove('open')
  if(!b||busy)return
  if(b.dataset.go)work(()=>go(b.dataset.go))
  if(b.dataset.example!==undefined){input.value=examples[b.dataset.example];input.focus()}
  if(b.dataset.tab){tab=b.dataset.tab;renderCase();$('main').scrollTop=0}
  if(b.id==='approve')action('approve')
  if(b.id==='retry')action('assess')
}
drawIcons()
work(()=>go('new'))

