const $ = s => document.querySelector(s)
const view = $('#view'), form = $('#composer'), input = $('textarea'), actor = $('#actor')
const esc = v => String(v ?? '').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const label = s => esc(s).replaceAll('_',' ')
const badge = s => `<span class="badge">${label(s)}</span>`
const list = items => '<ul>'+items.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>'
const details = (title,obj) => `<details><summary>${esc(title)}</summary><pre>${esc(typeof obj==='string'?obj:JSON.stringify(obj,null,2))}</pre></details>`
const icons = {bell:'M5 17h14l-2-4V9a5 5 0 0 0-10 0v4z M10 20h4',folder:'M3 6h7l2 2h9v12H3z',ticket:'M3 5h18v5a2 2 0 0 0 0 4v5H3v-5a2 2 0 0 0 0-4z M15 5v14',send:'M12 20V4m-7 7 7-7 7 7',chart:'M4 19V5m0 14h16M8 15v-4m5 4V6m5 9V9',spark:'M10 3Q10 12 2 12Q10 12 10 21Q10 12 18 12Q10 12 10 3M19 2v6m-3-3h6'}
function drawIcons(){
  document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=`<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[el.dataset.icon]}"/></svg>`)
}
let cases=[], current=null, page='new', tab='Conversation', busy=false, search=''
const drafts = new Map()
const examples = ['The collection dashboard is showing incorrect numbers.','We need AI to improve agent productivity.']
let role, configured
const login=$('#login')
async function boot(){
  const status=await api('/auth/status')
  configured=status.ready
  if(status.user){
    actor.value=status.user.name
    role=status.user.role
    $('#profile').textContent=actor.value+' / '+role
    document.querySelector('aside .primary').hidden=role!=='requester'
    document.body.classList.remove('locked')
    return work(()=>go(role==='requester'?'new':'cases'))
  }
  $('#heading').textContent=configured?'Sign in':'Set up your workspace'
  $('#intro').textContent=configured?'Choose your local account.':'Set a different password for each demo role. Use at least 12 characters and save them locally.'
  const names=Object.keys(status.roles)
  $('#fields').innerHTML=configured?
    '<label>Account<select name="name">'+names.map(n=>'<option value="'+esc(n)+'">'+esc(n)+' / '+esc(status.roles[n])+'</option>').join('')+'</select></label><label>Password<input type="password" name="password" autocomplete="current-password" required></label>':
    names.map(n=>'<label>'+esc(n)+' / '+esc(status.roles[n])+'<input type="password" autocomplete="new-password" required minlength="12" maxlength="128" name="'+esc(n)+'"></label>').join('')
  login.querySelector('button').textContent=configured?'Sign in':'Create accounts'
  login.querySelector('button').disabled=false
}
login.onsubmit=async e=>{
  e.preventDefault()
  const body=Object.fromEntries(new FormData(login))
  login.querySelector('button').disabled=true
  try{
    if(configured)await api('/auth/login',body)
    else await api('/auth/setup',{passwords:body})
    location.reload()
  }catch(err){$('#warning').textContent=err.message;login.querySelector('button').disabled=false}
}
$('#logout').onclick=async()=>{await api('/auth/logout',{});location.reload()}
async function api(url,data){
  const res=await fetch(url,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
  if(res.status===401 && role)location.reload()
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
  refreshInbox()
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
const inboxUrl=()=>'/follow-ups?actor='+encodeURIComponent(actor.value.trim())
function inbox(tasks){
  $('#pending').textContent=tasks.filter(t=>t.attention).length||''
  if(page!=='follow-ups')return
  view.innerHTML='<h1>Follow-ups</h1><p>For '+esc(actor.value.trim())+' &middot; Checked every minute</p>'+
    (tasks.map(t=>`<button class="item" data-go="${t.case_id}"><span>${esc(t.title)}<br><small>${esc(t.report.slice(0,90))} &middot; ${esc(new Date(t.due).toLocaleString())}</small></span>${badge(t.overdue?'overdue':t.attention?'action needed':'upcoming')}</button>`).join('')||'<p>No pending follow-ups.</p>')
}
async function refreshInbox(){
  if(!role)return
  const url=inboxUrl()
  try{const tasks=await api(url);if(url===inboxUrl())inbox(tasks)}
  catch{ $('#pending').textContent='?' }
}
setInterval(refreshInbox,60000)
function ticketControls(t){
  if(t.paused)return '<p>Updates paused while the case is under review.</p>'
  const who=actor.value.trim(), opts=[]
  if(role==='requester'&&who===t.requester){
    if(!['accepted','delivered'].includes(t.status))opts.push(['assign',t.owner?'Reassign':'Assign owner'])
    if(t.status==='delivered'&&!t.waiting_for)opts.push(['accept','Confirm outcome'])
    if(['delivered','accepted'].includes(t.status))opts.push(['reopen','Reopen'])
  }
  if(role==='engineer'&&who===t.owner){
    if(['open','blocked','reopened'].includes(t.status)&&!t.waiting_for)opts.push(['start','Start or resume'])
    if(['open','in_progress','reopened'].includes(t.status))opts.push(['block','Report blocker'])
    if(t.status==='in_progress'&&!t.waiting_for)opts.push(['deliver','Submit for verification'])
  }
  if(!opts.length)return ''
  return `<form class="ticket-update" data-case="${t.case_id}" data-ticket="${esc(t.id)}" data-version="${t.version}">
  <select aria-label="Ticket action" name="operation">${opts.map(([v,l])=>`<option value="${v}">${l}</option>`).join('')}</select>
  <select name="owner" aria-label="Owner name" ${opts[0][0]==='assign'?'required':'hidden disabled'}><option value="Lee">Lee / engineer</option></select>
  <input name="note" placeholder="Reason, blocker or outcome evidence" aria-label="Update note" required maxlength="2000">
  <button class="solid">Save update</button></form>`
}
function ticket(t){
  return `<article>${badge(t.status)}<h3>${esc(t.title)}</h3><small>Revision ${t.revision} &middot; ${esc(t.id.slice(-8))}</small><p>${esc(t.description)}</p>${list(t.acceptance_criteria)}
  ${t.report?`<p>Owner <b>${esc(t.owner||'Unassigned')}</b> &middot; Requested by ${esc(t.requester)}</p>
  ${t.waiting_for?`<p>Waiting for ${esc(t.waiting_for)}</p>`:''}
  ${t.note?`<p>Latest update &middot; ${esc(t.note)}</p>`:''}
  ${ticketControls(t)}<button data-go="${t.case_id}">Open case &rarr; ${esc(t.report.slice(0,60))}</button>`:''}</article>`
}
view.onchange=e=>{
  if(e.target.name!=='operation')return
  const field=e.target.form.elements.owner
  field.hidden=field.disabled=e.target.value!=='assign'
  field.required=!field.disabled
}
function timeline(e){
  let extra=''
  if(e.investigation){
    const f=e.investigation
    extra=details(f.source==='fictional calling sandbox'?'Calling policy, settings and log':'Ledger evidence',f)
  }
  if(e.resolution){
    const r=e.resolution
    extra=r.attempts.map(a=>`<details><summary>${esc(a.candidate)} &middot; ${a.error?'Error':a.passed?'Passed':'Failed'}</summary>${esc(a.hypothesis)}<pre>${esc(JSON.stringify(a,null,2))}</pre></details>`).join('')
    if(r.patch)extra+=details('Proposed patch',r.patch)
  }
  if(e.assessment)extra=details('Assessment details',e.assessment)
  if(e.assessment?.model_review?.related?.length)extra+='<button data-tab="Knowledge">View related cases &rarr;</button>'
  if(e.prd)extra='<button data-tab="Requirements">Review requirements &rarr;</button>'
  if(e.approval)extra='<button data-go="tickets">Manage tickets &rarr;</button>'+details('Tickets at approval',e.approval.tickets)
  return `<article class="${e.kind}"><small>${esc(e.actor)} &middot; ${label(e.kind)} &middot; v${e.version} &middot; ${esc(e.created_at)} UTC</small><p>${esc(e.text)}</p>${extra}</article>`
}
function requirements(){
  const docs=current.events.filter(e=>e.prd).reverse()
  if(!docs.length)return '<p>No PRD yet. Continue the conversation to clarify the problem and outcome.</p>'
  const e=docs[0], d=e.prd, latest=current.events.at(-1)
  const canReview=role==='approver' && latest===e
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
    ${latest===e&&!canReview?`<p>Sign in as Reviewer to resolve conflicts or approve.</p>`:''}</article>
    ${docs.slice(1).map(x=>details('Previous revision '+x.prd.revision,x.prd)).join('')}`
}
function knowledge(){
  const assessment=current.events.slice().reverse().find(e=>e.assessment)?.assessment
  const matches=assessment?.model_review?.related||[]
  const cards=matches.map(m=>`<article>${badge(m.exact?'matching report':'related case')} ${badge(m.step)}
    <h3>#${esc(m.id.slice(0,8))} &middot; ${esc(m.report)}</h3>
    <p>${Math.round(m.similarity*100)}% word overlap &middot; captured at v${m.version}</p>
    ${m.prd?details('Historical PRD',m.prd):''}
    ${m.feedback?`<b>${label(m.feedback.outcome)} &middot; ${m.feedback.current?'Current at retrieval':'Historical only'}</b><p>${esc(m.feedback.note)}</p>`:''}
    <button data-go="${esc(m.id)}">Open case &rarr;</button></article>`).join('')
  const history=current.feedback.slice().reverse().map(f=>`<article>${badge(f.outcome)} ${badge(f.category)}
    <p>${esc(f.note)}</p><small>${esc(f.actor)} &middot; v${f.version} &middot; ${esc(f.created_at)} UTC</small></article>`).join('')
  const editor=role!=='approver'?'':`<form class="card ticket-update" id="feedback"><h3>Record reviewer feedback</h3>
    <p>Record verified findings only. A proposed patch alone does not confirm a fix.</p>
    <label>Finding<select name="outcome"><option value="correction">Classification correction</option><option value="confirmed_resolution">Confirmed resolution</option></select></label>
    <label>Reviewed category<select name="category" required><option value="">Choose a category</option>${['bug','feature','enhancement','operational','duplicate','unknown'].map(k=>`<option>${k}</option>`).join('')}</select></label>
    <label>Evidence and rationale<textarea required maxlength="8000" name="note"></textarea></label>
    <button class="solid">Save feedback</button></form>`
  return `<h2>Related cases</h2>${cards||'<p>No matches at the last assessment.</p>'}<h2>Reviewer history</h2>${history||'<p>No feedback yet.</p>'}${editor}`
}
function renderCase(){
  const tabs=['Conversation','Requirements','Knowledge','Activity']
  view.innerHTML=`<div class="row"><h2>Case #${current.id.slice(0,8)}</h2>${badge(current.category)}${badge(current.next_step)}<button data-go="${current.id}">Refresh</button></div>
    <div class="tabs">${tabs.map(t=>`<button class="${t===tab?'active':''}" data-tab="${t}">${t}</button>`).join('')}</div>
    ${tab==='Knowledge'?knowledge():tab==='Requirements'?requirements():tab==='Activity'?current.events.slice().reverse().map(e=>details('v'+e.version+' '+e.kind+' / '+e.actor+' / '+e.created_at+' UTC',e)).join(''):current.events.map(timeline).join('')}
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
  const data=dest==='follow-ups'?await api(inboxUrl()):dest==='tickets'?await api('/tickets'):['new','cases'].includes(dest)?null:await api('/cases/'+dest)
  cases=rows;page=dest;current=null;input.value=drafts.get(dest)||''
  form.hidden=dest!=='new'
  $('main').scrollTop=0
  if(dest==='new'){
    $('#crumb').textContent='New case';input.placeholder='Describe an issue or share a feature idea...';welcome()
  }else if(dest==='cases'){
    $('#crumb').textContent='Cases'
    view.innerHTML='<h1>All cases</h1><input id="search" aria-label="Search cases" placeholder="Search cases or requesters"><div id="rows"></div>'
    search='';$('#search').oninput=e=>{search=e.target.value;caseRows()};caseRows()
  }else if(dest==='follow-ups'){
    $('#crumb').textContent='Follow-ups';inbox(data)
  }else if(dest==='tickets'){
    $('#crumb').textContent='Tickets'
    view.innerHTML='<h1>Engineering tickets</h1><p>Current approved tickets &middot; '+data.length+'</p><div class="grid">'+(data.map(ticket).join('')||'<p>Approve a PRD to create tickets.</p>')+'</div>'
  }else showCase(data)
  sidebar()
}
function action(route,extra={}){
  work(async()=>{
    if(!actor.value.trim())throw Error('Sign in to continue.')
    const body={actor:actor.value.trim(),...extra}
    if(current)body.version=current.version
    const c=await api((current?'/cases/'+current.id:'')+'/'+route,route==='assess'?{}:body)
    if(route==='chat'){input.value='';drafts.delete(page)}
    showCase(c,route==='feedback'?'Knowledge':route==='resolve-conflict'?'Requirements':'Conversation')
    cases=await api('/cases');sidebar()
  })
}
form.onsubmit=e=>{e.preventDefault();if(input.value.trim())action('chat',{text:input.value.trim()})}
input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit()}}
view.onsubmit=e=>{
  e.preventDefault()
  const data=Object.fromEntries(new FormData(e.target))
  if(e.target.id==='feedback')return action('feedback',{...data,previous:current.feedback.length})
  if(e.target.classList.contains('ticket-update')){
    const info=e.target.dataset
    return work(async()=>{
      await api('/cases/'+info.case+'/tickets/'+info.ticket,{...data,actor:actor.value.trim(),version:Number(info.version)})
      await go('tickets')
    })
  }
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
boot().catch(err=>$('#warning').textContent=err.message)
