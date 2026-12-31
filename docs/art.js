const paths = {
  terminal:'M4 5l7 7-7 7m9-1h7', globe:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20',
  link:'M10 13a5 5 0 0 0 7 .1l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7-.1l-4 4a5 5 0 0 0 7 7l2-2',
  play:'M6 4v16l14-8Z', sliders:'M3 7h6m4 0h8M3 17h10m4 0h4M9 4v6m8 4v6',down:'m6 9 6 6 6-6',
  arrow:'M4 12h16m-6-6 6 6-6 6', external:'M5 19 19 5M6 5h13v13',close:'M5 5l14 14M5 19 19 5',
  desktop:'M2 4h20v13H2zM12 17v4m-5 0h10',tablet:'M4 2h16v20H4zM11 19h2',phone:'M6 2h12v20H6zM11 19h2',
  copy:'M9 9h12v13H9zM5 15H3V2h12v3',star:'m12 2 3 6.6 7 1-5 5 1.2 7L12 18l-6.2 3.6 1.2-7-5-5 7-1Z',
  branch:'M6 3v12m0 0a3 3 0 1 0 .01 0M18 9a3 3 0 1 1 .01 0M18 9q0 7-10 7',
  refresh:'M20 10a8 8 0 1 0-1 7M20 4v6h-6',zip:'M3 15v6h18v-6M12 3v13m-5-5 5 5 5-5'
}
export function icon(name,size=17) {
  return '<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" aria-hidden="true" fill="'+(name==='play'?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>'
}
const repeat=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('')
export function decorate(){
  document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon))
  document.querySelector('#wave').innerHTML='<svg viewBox="0 0 600 340" preserveAspectRatio="none" fill="none" stroke="#5c87ff" stroke-opacity=".49">'+
    repeat(40,i=>'<path d="M-15 '+(142+i*4)+' C260 '+(300-i*7)+' 270 '+(-168+i*12)+' 635 '+(97+i*2.6)+'"/>')+'</svg>'
}
export function art(i){
  const colors=['#dce7ff','#e9e1ff','#d3f3ed']
  const ink=['#3158de','#7347c4','#14786f'][i]
  const designs=[
    repeat(12,r=>repeat(17,c=>'<circle cx="'+(20*c+10)+'" cy="'+(56+r*8+22*Math.sin(c/2+r/6))+'" r="'+(r%4===0?1.8:1.1)+'" opacity=".45"/>'))+
    repeat(3,k=>'<g transform="translate(0 '+(40-k*20)+')"><path fill="'+ink+'" d="M127 42v13a43 14 0 0 0 86 0V42Z"/><ellipse fill="#fff" cx="170" cy="42" rx="43" ry="14" stroke-width="2"/><path stroke="#fff" d="M194 64l9-3"/></g>'),
    repeat(9,k=>'<path d="M0 '+(50+10*k)+' 170 '+(-30+10*k)+' 340 '+(50+10*k)+'" opacity=".19"/>')+
    repeat(3,k=>'<g transform="translate(0 '+(38-k*19)+')"><path fill="'+ink+'" d="M111 50v6l59 29 59-29v-6Z"/><path stroke-width="2" fill="'+(k===2?'white':colors[i])+'" d="M111 50l59-29 59 29-59 29Z"/></g>')+
    repeat(6,k=>'<path stroke-width="4" d="M'+(144+k*9)+' '+(40+k*4)+'l8-4"/>'),
    repeat(14,k=>'<path d="M'+(k*28)+' 0l-50 136" opacity=".12"/>')+
    repeat(2,k=>'<g transform="translate('+(98+k*76)+' '+(19+k*14)+')">'+
      '<rect x="3" y="4" width="65" height="82" rx="8" fill="'+ink+'"/>'+
      '<rect width="65" height="82" rx="8" fill="#f5fffc" stroke-width="2"/>'+
      '<path stroke-width="3" stroke-linecap="round" d="M12 15h26m-19 10h32M19 56h27M12 66h18"/>'+
      '<rect x="5" y="32" width="55" height="16" rx="3" stroke="none" fill="'+(k?'#8de6bd':'#ffc7ba')+'"/>'+
      '<path stroke-width="2" d="M10 40h8m5 0h28'+(k?'M14 36v8':'')+'"/></g>')
  ]
  return '<svg class="art" viewBox="0 0 340 136" aria-hidden="true" style="background:'+colors[i]+'" stroke="'+ink+'" fill="none">'+designs[i]+'</svg>'
}
