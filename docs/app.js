import {icon,art,decorate} from './art.js'
import {local,parse,refs,api,resolve,prepare,standalone,discover,entryProject} from './source.js'

const $=id=>document.getElementById(id)
const examples=[
  ['Instant Dataset','ejoliet/playground','instant-dataset','instant-dataset'],
  ['ZipPeek','ejoliet/ejoliet.github.io','master','zippeek'],
  ['JSON Diff','simonw/tools','main','json-diff.html']
].map(([name,slug,ref,path])=>({name,slug,ref,path}))
const command='uvx --from git+https://github.com/ejoliet/uvweb uvweb'
const panes=[]
let starred=false, comparing=false, busy=false
const source=p=>'https://github.com/'+p.slug+(standalone(p.path)?'/blob/':'/tree/')+[p.ref,p.path].filter(Boolean).map(s=>s.split('/').map(encodeURIComponent).join('/')).join('/')
const key=p=>JSON.stringify([p.slug,p.ref,p.path])
const read=id=>{try{return JSON.parse(localStorage.getItem('uvweb-'+id))||[]}catch{return []}}
let recent=read('recent'),stars=read('stars')
function save(){
  try{
    localStorage.setItem('uvweb-recent',JSON.stringify(recent))
    localStorage.setItem('uvweb-stars',JSON.stringify(stars))
  }catch{notice('Browser storage unavailable. Changes last for this tab only.')}
}
function notice(text='',error=false){
  $('message').textContent=text
  $('message').className=error?'error':''
}
function element(tag,cls,text){
  const el=document.createElement(tag)
  if(cls) el.className=cls
  if(text) el.textContent=text
  return el
}
function button(name,title,fn){
  const b=element('button')
  b.title=title
  b.setAttribute('aria-label',title)
  b.innerHTML=icon(name)
  b.onclick=fn
  return b
}
function favorite(p,card=false){
  const has=stars.some(s=>key(s)===key(p))
  const b=button('star',has?'Unstar project':'Star project',()=>{
    stars=has?stars.filter(s=>key(s)!==key(p)):[p,...stars]
    save()
    render()
  })
  b.classList.toggle('star',card)
  b.classList.toggle('lit',has)
  return b
}
function render(){
  $('home').classList.toggle('active',!starred)
  $('saved').classList.toggle('active',starred)
  $('launcher').hidden=$('samples').hidden=starred
  $('stage').hidden=starred||!panes.length
  $('history').hidden=!starred&&!recent.length
  $('listTitle').textContent=starred?'Starred projects':'Recent projects'
  $('clear').hidden=starred
  $('list').replaceChildren()
  const entries=starred?stars:recent
  if(!entries.length) $('list').textContent='Star an example or recent project to keep it here.'
  for(const p of entries){
    const row=element('div','entry')
    const b=element('button','',p.slug+(p.path?' / '+p.path:''))
    b.append(element('small','meta',p.ref+(p.sha?' · '+p.sha.slice(0,7):'')))
    b.onclick=()=>run(p)
    row.append(b,favorite(p),button('play','Run preview',()=>run(p)))
    if(local) row.append(button('desktop','Run cached snapshot',()=>run({...p,cached:true})))
    $('list').append(row)
  }
  $('cards').replaceChildren()
  examples.forEach((p,i)=>{
    const card=element('div','card')
    const b=element('button','launchCard')
    b.innerHTML=art(i)+'<div class="info"><strong>'+p.name+icon('arrow',20)+'</strong><small>'+icon('branch',14)+p.slug+'</small></div>'
    b.onclick=()=>run(p)
    card.append(b,favorite(p,true))
    $('cards').append(card)
  })
}
function setForm(p){
  $('url').value=source(p)
  $('ref').value=p.ref
  $('folder').value=p.path
  $('cached').checked=!!p.cached
}
function advanced(open){
  $('advanced').hidden=!open
  $('options').setAttribute('aria-expanded',String(open))
}
function remove(pane,keep){
  panes.splice(panes.indexOf(pane),1)
  pane.box.remove()
  if(local && pane.url!==keep && !panes.some(p=>p.url===pane.url))
    api({action:'stop',url:pane.url}).catch(()=>notice('Could not contact the local helper.',true))
  if(!panes.length) $('stage').hidden=true
}
function show(p,result,replace){
  const {url,sha,html}=result
  const box=element('div','pane'), bar=element('div','tools'), frame=element('iframe')
  frame.title=p.slug+' '+p.ref
  frame.referrerPolicy='no-referrer'
  const entry={box,frame,url,p,logs:[]}
  const label=element('b','',p.path.replace(/\/$/,'').split('/').pop()||p.slug)
  label.title=source(p)
  bar.append(label,element('span','meta',p.ref+' · '+sha.slice(0,7)),element('span','spacer'))
  const deep=new URL('./',location.href)
  deep.hash='project='+encodeURIComponent(source(p))
  bar.append(button('refresh','Check for updates and reload',()=>run({...p,cached:false},entry)),
    button('link','Copy launcher link',()=>copy(deep.href)),
    button('zip','Download repository ZIP',()=>window.open('https://github.com/'+p.slug+'/archive/'+sha+'.zip','_blank','noopener')),
    button('external','Open in new tab',()=>window.open(local?url:deep.href.replace('#project=','#run='),'_blank','noopener')),
    button('close','Stop preview',()=>remove(entry)))
  box.append(bar,frame)
  if(local){
    frame.setAttribute('sandbox','allow-scripts allow-same-origin allow-downloads allow-forms allow-popups allow-popups-to-escape-sandbox')
    frame.src=url
  }else{
    frame.setAttribute('sandbox','allow-scripts allow-forms allow-downloads')
    frame.srcdoc=html
    const log=element('details')
    entry.out=element('pre','','No errors or fetch activity reported.')
    log.append(element('summary','','Errors & fetch activity'),entry.out)
    box.append(log)
  }
  if(replace && panes.includes(replace)){
    replace.box.before(box)
    remove(replace,url)
  }else{
    if(!comparing || panes.length>=2) for(const old of [...panes]) remove(old,url)
    $('panes').append(box)
  }
  panes.push(entry)
  comparing=false
  $('compare').textContent='Compare'
  $('stage').hidden=false
  $('stage').scrollIntoView({block:'start'})
}
addEventListener('message',event=>{
  const pane=panes.find(p=>p.frame.contentWindow===event.source)
  if(!pane?.out || typeof event.data?.uvweb!=='string')return
  pane.logs.push(event.data.uvweb.slice(0,500))
  pane.logs=pane.logs.slice(-50)
  pane.out.textContent=pane.logs.join('\n')
})
function resetPicker(){
  $('picker').hidden=true
  $('choices').replaceChildren()
  $('filter').oninput=$('filter').onkeydown=$('more').onclick=null
}

async function pick(project){
  notice('Finding HTML files…')
  const p={...project,path:''}
  const {files,sha,mirror}=await discover(p)
  setForm(p)
  files.sort((a,b)=>a.localeCompare(b,undefined,{numeric:true,sensitivity:'base'}))
  $('total').textContent=files.length
  $('origin').textContent=p.slug+' · '+p.ref+(sha!==p.ref?' · '+sha.slice(0,7):'')
  $('mirror').hidden=!mirror
  const filter=$('filter'), list=$('choices')
  filter.value=''
  let matches,shown
  function append(){
    const batch=matches.slice(shown,shown+500)
    for(const path of batch){
      const b=element('button','',path)
      b.insertAdjacentHTML('beforeend',icon('play',14))
      b.onclick=()=>run({...p,path},null,'selection',sha)
      list.append(b)
    }
    shown+=batch.length
    $('more').hidden=shown>=matches.length
    $('matches').textContent=!files.length?'No HTML files on this ref.':
      !matches.length?'No matches':shown+' of '+matches.length
  }
  function search(){
    const query=filter.value.toLowerCase().trim()
    matches=files.filter(name=>name.toLowerCase().includes(query))
    shown=0
    list.replaceChildren()
    append()
    list.scrollTop=0
  }
  filter.oninput=search
  filter.onkeydown=e=>{
    if(e.key==='Enter') list.firstElementChild?.click()
    if(e.key==='ArrowDown'){e.preventDefault();list.firstElementChild?.focus()}
  }
  $('more').onclick=append
  search()
  notice()
  $('picker').hidden=false
  $('picker').open=true
  $('picker').scrollIntoView({block:'nearest'})
  filter.focus({preventScroll:true})
}

async function run(project,replace,mode,revision){
  if(busy)return
  busy=true
  starred=false
  render()
  $('launch').inert=true
  if(mode!=='selection') resetPicker()
  notice(local?'Reading Git snapshot…':'Loading public project…')
  try{
    const p=project || await resolve($('url').value.trim(),$('ref').value.trim(),$('folder').value.trim(),$('cached').checked)
    if(mode==='browse' || (!project && !p.path)){
      await pick(p)
      return
    }
    setForm(p)
    const result=await prepare(entryProject(p),revision)
    if(result.missing){
      await pick(p)
      return
    }
    $('picker').open=false
    const previous=recent.find(r=>key(p)===key(r))
    const changed=previous && previous.sha!==result.sha
    const record={slug:p.slug,path:p.path,ref:p.ref,sha:result.sha}
    recent=[record,...recent.filter(r=>key(r)!==key(p))].slice(0,15)
    save()
    notice((changed?'Revision changed from '+previous.sha.slice(0,7)+' to '+result.sha.slice(0,7)+'. ':'')+
      (local?(p.cached?'Cached snapshot. ':'')+'Open in a new tab for full service worker support.':
      'Sandboxed preview. Use the local helper for service workers and browser storage.'))
    render()
    show(record,result,replace)
  }catch(e){
    notice(e.message,true)
    $('message').scrollIntoView({block:'nearest'})
  }finally{busy=false;$('launch').inert=false}
}
async function copy(text){
  try{
    await navigator.clipboard.writeText(text)
    if($('help').open) $('copied').textContent='Copied. Paste into Terminal and press Return.'
    else notice('Launcher link copied.')
  }catch{window.prompt('Copy this text',text)}
}
decorate()
if(local){
  $('mode').textContent='Local mode'
  $('lead').textContent='Paste a GitHub URL to serve a public or private project on this computer.'
  $('local').querySelector('span').textContent='Helper running'
  $('offline').hidden=false
}
$('local').onclick=()=>{
  let input=$('url').value.trim()
  try{parse(input);if(!input.startsWith('https://github.com/')) input='https://github.com/'+input}catch{input=''}
  $('cmd').textContent=command+(input?' '+("'"+input.replaceAll("'","'\\''")+"'"):'')
  $('handoff').href=(local?location.origin:'http://127.0.0.1:8787')+'/'+(input?'#project='+encodeURIComponent(input):'')
  $('help').showModal()
}
$('copy').onclick=()=>copy($('cmd').textContent)
$('dismiss').onclick=()=>$('help').close()
$('home').onclick=()=>{starred=false;render()}
$('saved').onclick=()=>{starred=true;render()}
$('clear').onclick=()=>{recent=[];save();render()}
$('launch').onsubmit=e=>{e.preventDefault();run()}
$('options').onclick=()=>advanced($('advanced').hidden)
$('example').onclick=()=>run(examples[0])
$('browse').onclick=()=>{if($('url').reportValidity())run(null,null,'browse')}
$('tools').onclick=()=>run({slug:'simonw/tools',ref:'main',path:''},null,'browse')
$('ref').oninput=$('folder').oninput=$('cached').onchange=resetPicker
$('url').oninput=()=>{
  $('ref').value=$('folder').value=''
  $('refs').replaceChildren()
  resetPicker()
  $('cached').checked=false
}
$('discover').onclick=async()=>{
  try{
    const {slug}=parse($('url').value.trim())
    notice('Reading branches and tags…')
    const info=await refs(slug)
    $('refs').replaceChildren(...info.names.map(n=>new Option(n,n)))
    $('ref').focus()
    notice(info.names.length+' refs loaded. Choose one or type a commit ID.')
    $('ref').showPicker?.()
  }catch(e){if(e.name!=='NotAllowedError')notice(e.message,true)}
}
$('close').onclick=()=>{for(const p of [...panes])remove(p);notice();comparing=false;$('compare').textContent='Compare'}
$('compare').onclick=()=>{
  comparing=!comparing
  $('compare').textContent=comparing?'Cancel':'Compare'
  if(comparing){
    if(panes.length===2)remove(panes[1])
    setForm(panes[0].p)
    advanced(true)
    $('ref').focus()
    $('ref').select()
    notice('Choose a second ref or URL and run it alongside the current preview.')
  }else notice()
}
for(const b of document.querySelectorAll('[data-size]')){
  b.onclick=()=>{
    for(const other of document.querySelectorAll('[data-size]'))other.classList.toggle('selected',other===b)
    $('panes').style.setProperty('--size',b.dataset.size)
  }
}
render()
const params=new URLSearchParams(location.hash.slice(1))
const target=params.get('project')||params.get('run')
if(target){
  $('url').value=target
  if(params.has('run')){
    if(!local || target===document.documentElement.dataset.start)run()
    else notice('Review the GitHub URL and click Run preview to use your local Git credentials.')
  }
}
