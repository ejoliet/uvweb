export const local = document.documentElement.dataset.local === 'true'
const encodePath = s => s.split('/').map(encodeURIComponent).join('/')
export const standalone = path => /\.html$/i.test(path)
export function parse(input) {
  const url = new URL(/^https?:/i.test(input) ? input : 'https://github.com/' + input)
  const [, owner, repo, kind, ...parts] = url.pathname.replace(/\/+$/, '').split('/')
  const slug = owner + '/' + (repo || '').replace(/\.git$/, '')
  if(url.origin !== 'https://github.com' || url.username || url.password ||
     !/^[\w-]+\/[\w.-]+$/.test(slug) || (kind && !['tree','blob'].includes(kind)))
    throw Error('Use owner/repo or a GitHub repository, tree or index.html URL.')
  if(kind==='blob'){
    if(parts.length<2 || !standalone(decodeURIComponent(parts.at(-1)))) throw Error('Choose an HTML file or a folder.')
    if(parts.at(-1)==='index.html') parts.pop()
  }
  return {slug, kind, tail:parts.map(decodeURIComponent).join('/')}
}

export async function api(body){
  const response = await fetch('/api',{method:'POST', headers:{'X-UVWeb':'1','Content-Type':'application/json'}, body:JSON.stringify(body)})
  const data = await response.json()
  if(!response.ok) throw Error(data.error || 'Helper request failed.')
  return data
}

class MetadataUnavailable extends Error {}
async function github(slug, route){
  let res
  try{
    res = await fetch('https://api.github.com/repos/'+slug+route,{cache:'no-store'})
  }catch{
    throw new MetadataUnavailable('Cannot reach the GitHub API. Try the local helper.')
  }
  if(res.status===403 || res.status===429)
    throw new MetadataUnavailable('GitHub limited browser requests. Try the local helper.')
  if(!res.ok) throw Error('GitHub could not load this repository or ref. For private projects use the local helper.')
  return res.json()
}
export async function refs(slug){
  if(local) return api({action:'refs',slug})
  const [repo,heads,tags] = await Promise.all(['','/branches?per_page=100','/tags?per_page=100'].map(route=>github(slug,route)))
  return {default:repo.default_branch,names:[...new Set([repo.default_branch,...[...heads,...tags].map(r=>r.name)])]}
}

export async function resolve(input, ref, path, cached=false){
  const {slug,kind,tail} = parse(input)
  if(!ref && tail && /^[a-f0-9]{40}(\/|$)/i.test(tail)) ref=tail.split('/')[0]
  if(!ref){
    if(cached) throw Error('Enter the cached branch or commit in Branch & folder.')
    let info
    try{info=await refs(slug)}
    catch(e){
      if(local || !tail || !(e instanceof MetadataUnavailable)) throw e
      info={names:[tail.split('/')[0]]}
    }
    ref = tail ? info.names.filter(n=>tail===n || tail.startsWith(n+'/')).sort((a,b)=>b.length-a.length)[0] : info.default
    if(!ref) throw Error('Branch not listed. Enter the exact ref and folder under Branch & folder.')
  }
  if(!path && tail.startsWith(ref+'/')) path=tail.slice(ref.length+1)
  // Keep directory URLs unambiguous even for a folder named e.g. "demo.html".
  const folder = path.endsWith('/') || (kind==='tree' && tail===ref+'/'+path)
  path=path.replace(/^\/+|\/+$/g,'')
  if(folder && standalone(path)) path+='/'
  if(path.split('/').includes('..')) throw Error('Choose a folder inside the repository.')
  return {slug,ref,path,cached}
}

// Use an opaque worker entry inside the sandbox. A static import preserves
// import.meta.url and queues early messages until the module is evaluated.
function bridge(){
  const send = message => parent.postMessage({uvweb:String(message).slice(0,500)},'*')
  addEventListener('error',e=>send(e.message || 'Could not load '+(e.target.src||e.target.href)),true)
  addEventListener('unhandledrejection',e=>send(e.reason))
  const original=console.error
  console.error=(...args)=>{send(args.join(' ')); original.apply(console,args)}
  const request=window.fetch.bind(window)
  window.fetch=async(...args)=>{
    const res=await request(...args)
    send(res.status+' '+res.url.split('?')[0])
    return res
  }
  window.Worker=class extends Worker{
    constructor(src,opts){
      const target = new URL(src,document.baseURI)
      if(!/^https?:$/.test(target.protocol)){super(src,opts);return}
      const url=JSON.stringify(target.href)
      const code=opts?.type==='module'?'import '+url:'importScripts('+url+')'
      super('data:text/javascript;charset=utf-8,'+encodeURIComponent(code),opts)
      this.addEventListener('error',e=>send(e.message||'Worker failed to load'))
    }
  }
}

export async function prepare(project){
  if(local) return api(project)
  const {slug,ref,path} = project
  let sha=ref
  if(!/^[a-f0-9]{40}$/i.test(ref)){
    try{sha=(await github(slug,'/commits/'+encodeURIComponent(ref))).sha}
    catch(e){
      if(!(e instanceof MetadataUnavailable) || !/^[a-z0-9_.-]+$/i.test(ref))throw e
      // A simple ref can still be loaded from the public raw file host.
    }
  }
  const file = standalone(path)
  const parts = path.replace(/\/$/,'').split('/')
  const entry = file ? encodeURIComponent(parts.pop()) : 'index.html'
  const dir = encodePath(parts.join('/'))
  const root = slug+'/'+sha+'/'+(dir ? dir+'/' : '')
  const response = await fetch('https://raw.githubusercontent.com/'+root+entry)
  if(file && response.status===404) throw Error('HTML file not found on this ref.')
  if(response.status===404){
    const tree=await github(slug,'/git/trees/'+sha+'?recursive=1')
    const dirs=tree.tree.filter(f=>f.type==='blob' && /(^|\/)index\.html$/.test(f.path)).map(f=>f.path.slice(0,-10).replace(/\/$/,''))
    if(!dirs.length) throw Error('No index.html found. Choose a branch with a built static site.')
    return {dirs}
  }
  if(!response.ok) throw Error('Could not read HTML ('+response.status+').')
  const base='https://cdn.jsdelivr.net/gh/'+slug+'@'+sha+'/'+(dir ? dir+'/' : '')
  const html=await response.text()
  const start='<base href="'+base+'"><script>('+bridge.toString()+')()</script>'
  return {sha,html:'<!doctype html>'+start+html.replace(/<!doctype[^>]*>/i,'')}
}
