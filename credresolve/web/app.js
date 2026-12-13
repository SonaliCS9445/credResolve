const $ = s => document.querySelector(s)
const view = $('#view'), scroll = $('#workspace-scroll'), form = $('#composer')
const input = $('#composer textarea'), actor = $('#actor'), dock = $('#composer-dock')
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
const examples = [
  {title: 'Reconcile the dashboard', icon: 'chart', text: 'The collection dashboard is showing incorrect numbers.',
    hint: 'North · 2026-12-01 · Expected ₹1,200, observed ₹1,500'},
  {title: 'Draft a productivity brief', icon: 'spark', text: 'We need AI to improve agent productivity.',
    hint: 'After-call notes take 10 minutes. Target 5 minutes with manual review.'},
  {title: 'Check the calling cutoff', icon: 'bell',
    text: 'The system is not allowing agents to call customers after 7 PM. Please fix this.',
    hint: 'North · 2026-12-01 · Denial at 19:05 Asia/Kolkata'},
  {title: 'Resolve conflicting goals', icon: 'folder', caseSearch: 'productivity',
    hint: 'Open the productivity case. As Lee, propose a 3-minute target.'},
  {title: 'Escalate a failed repair', icon: 'ticket', fixture: 'failed_repair',
    text: 'The collection dashboard is showing incorrect numbers.',
    hint: 'Use the North ledger example. An extra settlement row defeats both candidates.'}
]
const providerNames = {codex:'Codex CLI',bedrock:'Amazon Ergo-1.0',offline:'Offline rehearsal',
  llama:'Local Qwen',ollama:'Ollama'}
const nextActions = {assess:'Retry the pending assessment.',clarify:'Requester · Provide the missing details.',
  review_fix:'Engineer · Inspect the candidate and test results.',escalate:'Engineering or Operations · Review the latest evidence.',
  verify:'Requester · Verify that the outcome addresses the report.',await_approval:'Reviewer · Review the current requirements.',
  resolve_conflict:'Reviewer · Record which requirement was agreed.',track_tickets:'Open Tickets to follow delivery.',
  blocked:'Open Follow-ups to review the blocker.',verify_delivery:'Requester · Review the delivery evidence.',
  closed:'The requester confirmed the outcome.'}
let role, configured, github, fixture='standard'
const login=$('#login')
async function boot(){
  const status=await api('/auth/status')
  configured=status.ready
  if(status.user){
    actor.value=status.user.name
    role=status.user.role
    $('#profile').textContent=actor.value+' / '+role
    $('#provider').textContent=providerNames[status.provider] || 'Provider unavailable'
    github=(await api('/settings')).github_target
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
  const provider=$('#provider')
  const providerLabel=provider.textContent
  provider.textContent='Working…'
  notice.textContent=''
  $('main').setAttribute('aria-busy','true')
  try{await fn();notice.textContent=current?.assessment_error||''}
  catch(e){notice.textContent=e.message}
  finally{busy=false;provider.textContent=providerLabel;$('main').setAttribute('aria-busy','false')}
}
function sidebar(){
  refreshInbox()
  $('#count').textContent=cases.length
  $('#recent').innerHTML=cases.slice(0,12).map(c=>`<button data-go="${c.id}" title="${esc(c.report)}">${esc(c.report)}</button>`).join('')||'<p>No cases yet</p>'
  document.querySelectorAll('[data-go]').forEach(b=>b.classList.toggle('selected',b.dataset.go===page && page!=='new'))
}
function welcome(){
  view.innerHTML=`<div class="hero"><h1>Open a case</h1><p>Describe what happened, who it affects, and what outcome you need. Use synthetic data.</p></div>
  <div id="intake-composer"></div><p id="fixture-note" hidden>Synthetic failure fixture selected</p>
  <section class="scenarios"><h2>Try a sample case</h2><div class="scenario-grid">${examples.map((x,i)=>`
  <button class="card" data-example="${i}"><i data-icon="${x.icon}" aria-hidden="true"></i><span><b>${esc(x.title)}</b><span>${esc(x.hint)}</span></span></button>`).join('')}</div></section>`
  $('#intake-composer').append(form)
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
    if(r.patch)extra+='<details><summary>Proposed patch</summary><pre class="diff">'+r.patch.split('\n').map(line=>
      `<span class="${line.startsWith('+')?'added':line.startsWith('-')?'removed':''}">${esc(line)}</span>`).join('\n')+'</pre></details>'
  }
  if(e.assessment)extra=details('Assessment details',e.assessment)
  if(e.assessment?.model_review?.related?.length)extra+='<button data-tab="Knowledge">View related cases &rarr;</button>'
  if(e.prd)extra='<button data-tab="Requirements">Review requirements &rarr;</button>'
  if(e.approval)extra='<button data-go="tickets">Manage tickets &rarr;</button>'+details('Tickets at approval',e.approval.tickets)
  if(e.draft_pr && /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/pull\/\d+$/.test(e.draft_pr.url))
    extra+=`<a href="${esc(e.draft_pr.url)}" target="_blank" rel="noopener">Open draft pull request</a>`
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
    ${d.agent_proposal?`<h3>Agent suggestion</h3><p>${esc(d.agent_proposal)}</p>`:''}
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
  if(form.parentElement!==dock)dock.append(form)
  const tabs=['Conversation','Evidence','Requirements','Knowledge','Activity']
  const last=current.events.at(-1)
  const report=current.events.findLast(e=>e.resolution)?.resolution
  const evidence=current.events.filter(e=>e.investigation||e.resolution||e.assessment)
  const patchActions=current.next_step==='review_fix' && role==='engineer'
    ? `<button id="accept_patch" class="solid">Accept tested patch</button>
       ${github && last.kind!=='draft_pr'?'<button id="publish">Publish draft PR</button>':''}`:''
  const requesterActions=current.next_step==='verify' && actor.value===current.requester
    ? '<button id="confirm" class="solid">Confirm outcome</button><button id="reopen">Reopen case</button>':''
  const download=current.next_step==='review_fix' && report?.patch?'<button id="download_patch">Download patch</button>':''
  view.innerHTML=`<div class="case-heading"><span class="eyebrow">Case ${current.id.slice(0,8)}</span>
    <h1>${esc(current.events[0].text)}</h1><div class="row">${badge(current.category)}${badge(current.next_step)}
    ${current.fixture==='failed_repair'?badge('failure fixture'):''}<button data-go="${current.id}">Refresh</button></div></div>
    ${nextActions[current.next_step]?`<p class="next-action">${nextActions[current.next_step]}</p>`:''}
    ${patchActions||requesterActions||download?`<div class="actions row">${patchActions}${requesterActions}${download}</div>`:''}
    <div class="tabs">${tabs.map(t=>`<button class="${t===tab?'active':''}" data-tab="${t}">${t}</button>`).join('')}</div>
    ${tab==='Knowledge'?knowledge():tab==='Requirements'?requirements():tab==='Evidence'?evidence.map(timeline).join('')||'<p>No evidence yet.</p>':tab==='Activity'?current.events.slice().reverse().map(e=>details('v'+e.version+' '+e.kind+' / '+e.actor+' / '+e.created_at+' UTC',e)).join(''):current.events.map(timeline).join('')}
    ${current.next_step==='assess'||current.next_step==='propose_fix'?'<button class="solid" id="retry">Retry assessment</button>':''}`
  form.hidden=tab!=='Conversation'||current.next_step==='closed'
}
function showCase(c,selected='Conversation'){
  current=c;page=c.id;tab=selected
  $('#crumb').textContent='Case #'+page.slice(0,8)
  input.placeholder='Add a message…'
  renderCase()
  if(tab==='Conversation')scroll.scrollTop=scroll.scrollHeight
}
async function go(dest){
  drafts.set(page,input.value)
  const rows=await api('/cases')
  const data=dest==='follow-ups'?await api(inboxUrl()):dest==='tickets'?await api('/tickets'):['new','cases'].includes(dest)?null:await api('/cases/'+dest)
  cases=rows;page=dest;current=null;input.value=drafts.get(dest)||''
  if(form.parentElement!==dock)dock.append(form)
  form.hidden=dest!=='new'
  scroll.scrollTop=0
  if(dest==='new'){
    fixture='standard'
    $('#crumb').textContent='New case';input.placeholder='Describe the issue or idea…';welcome()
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
form.onsubmit=e=>{e.preventDefault();if(input.value.trim())action('chat',
  current?{text:input.value.trim()}:{text:input.value.trim(),fixture})}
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
  if(b?.id==='menu'){b.setAttribute('aria-expanded',document.body.classList.toggle('open'));return}
  if(!e.target.closest('aside')||b?.dataset.go)document.body.classList.remove('open')
  $('#menu').setAttribute('aria-expanded',document.body.classList.contains('open'))
  if(!b||busy)return
  if(b.dataset.go)work(()=>go(b.dataset.go))
  if(b.dataset.example!==undefined){
    const example=examples[b.dataset.example]
    if(example.caseSearch)return work(async()=>{
      await go('cases');$('#search').value=example.caseSearch;search=example.caseSearch;caseRows()
    })
    fixture=example.fixture||'standard'
    $('#fixture-note').hidden=fixture!=='failed_repair'
    view.querySelectorAll('[data-example]').forEach(card=>card.classList.toggle('chosen',card===b))
    input.value=example.text;input.focus()
  }
  if(b.dataset.tab){tab=b.dataset.tab;renderCase();scroll.scrollTop=0}
  if(b.id==='approve')action('approve')
  if(b.id==='retry')action('assess')
  if(['accept_patch','confirm','reopen'].includes(b.id)){
    const note=window.prompt(b.id==='reopen'?'What still needs to be fixed?':'Record what you verified.')
    if(note?.trim())action('outcome',{operation:b.id,note:note.trim()})
  }
  if(b.id==='publish'&&github && window.confirm(`Publish the tested change as a draft to ${github.repository} / ${github.base}?`))
    action('publish',{...github,confirm:true})
  if(b.id==='download_patch'){
    const report=current.events.findLast(e=>e.resolution)?.resolution
    const url=URL.createObjectURL(new Blob([report.patch],{type:'text/x-diff'}))
    const link=document.createElement('a');link.href=url;link.download='collections.patch';link.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
}
drawIcons()
boot().catch(err=>$('#warning').textContent=err.message)
