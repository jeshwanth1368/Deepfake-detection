'use strict';
const $=id=>document.getElementById(id),form=$('form'),out=$('out')
const mean=a=>a.reduce((x,y)=>x+y,0)/a.length
function add(root,tag,value='',style=''){
 const n=document.createElement(tag);n.textContent=value;n.className=style;root.append(n);return n
}
let result,blocks=[],db
const busy=b=>{for(const n of [...form.elements,$('demo'),$('past')])n.disabled=b}
function resetView(){
 out.replaceChildren($('empty').content.cloneNode(true));$('exports').hidden=true;$('error').textContent='';result=null
}
function fields(){
 const file=$('media').files[0],image=file&&/\.(png|webp|jpe?g)$/i.test(file.name)
 const visual=image||(file&&/\.(webm|mp4|avi|mov|m4v|mkv)$/i.test(file.name))
 $('filename').textContent=file?file.name:'Choose a file or drop it here'
 $('mediaOpts').hidden=$('visualFields').hidden=!visual
 $('portraitOption').hidden=!image
 $('searchBox').hidden=!$('online').checked
 $('translation').hidden=!/[\u0900-\u097f\u0c00-\u0c7f]/.test($('claim').value)
}
function loadFile(file){
 const dt=new DataTransfer();dt.items.add(file);$('media').files=dt.files;fields()
}
form.oninput=fields
form.onreset=()=>{resetView();setTimeout(fields,0)}
$('zone').ondragover=e=>{e.preventDefault();$('zone').classList.add('drag')}
$('zone').ondragleave=()=>{$('zone').classList.remove('drag')}
$('zone').ondrop=e=>{e.preventDefault();$('zone').classList.remove('drag');if(e.dataTransfer.files.length)loadFile(e.dataTransfer.files[0])}
$('demo').onclick=async()=>{
 const keep=$('remember').checked
 form.reset();$('remember').checked=keep
 try{
  const res=await fetch('/static/astronaut.png')
  if(!res.ok)throw Error('Could not load the demo image.')
  loadFile(new File([await res.blob()],'astronaut.png',{type:'image/png'}))
  $('claim').value='The photograph shows a dog playing in the snow.'
  $('alternative').value='An astronaut in an orange suit.'
  $('reference').value='The photograph shows a woman wearing an orange space suit.'
  fields();form.requestSubmit()
 }catch(e){$('error').textContent=e.message}
}
function section(title){const a=add(out,'article');add(a,'h3',title);blocks.push({title});return a}
function line(a,text,style=''){add(a,'p',text,style);blocks.push({text})}
function metric(a,title,value){
 const n=add(a,'div',title,'metric');add(n,'b',value);blocks.push({text:title+'  ·  '+value})
}
function shot(a,image,label){
 const box=add(a,'figure'),img=add(box,'img');img.src='data:image/jpeg;base64,'+image;img.alt=label
 add(box,'figcaption',label);blocks.push({image,label})
}
function bar(a,label,pct){
 const row=add(a,'div','','row');add(row,'span',label);add(row,'strong',pct+'%')
 const track=add(a,'div','','bar');add(track,'div').style.width=pct+'%'
 blocks.push({text:label+'  ·  '+pct+'%'})
}
function show(r){
 result=r;blocks=[];out.replaceChildren()
 $('exports').hidden=false
 line(out,(r.filename||'Text review')+'  ·  '+new Date(r.time).toLocaleString()+'  ·  '+r.elapsed+' s','note')
 if(r.claim)line(out,'Claim — '+r.claim)
 if(r.kind==='video')line(out,'Video scores cover '+r.samples.length+' sampled frames. Edits between frames can be missed.')
 for(const msg of r.warnings)line(out,msg,'hint')
 if(r.samples){
  const a=section('Visual screening'),scores=r.samples.map(x=>x.deepfake),metrics=add(a,'div','','metrics')
  const avg=mean(scores)
  metric(metrics,'Deepfake score',avg.toFixed(1)+'%')
  if(scores.length>1)metric(metrics,'Highest frame',Math.max(...scores)+'%')
  if(r.portrait!=null)metric(metrics,'StyleGAN portrait',r.portrait+'%')
  line(a,'Higher scores indicate stronger model signals. The general model got 25 of 40 face images right in a small test. Scores do not prove authenticity.')
  if(r.portrait!=null)line(a,'Portrait screening is specialized for square, centered faces. Other generators, edits or compression may invalidate it.')
  const grid=add(a,'div','',scores.length>1?'frames':'pair')
  r.samples.forEach((x,i)=>shot(grid,x.thumb,x.seconds==null?'Original':x.seconds+' s · '+x.deepfake+'%'))
  if(r.map){
   shot(scores.length>1?a:grid,r.map.image,scores.length>1?'Sensitivity at '+r.samples[r.map.index].seconds+' s':'Model sensitivity')
   line(a,'Orange marks regions where blurring lowered the score. Largest drop was '+r.map.peak+' points. This does not locate a proven edit.')
  }
  if(r.caption){
   const b=section('Caption comparison')
   const vals=r.samples.map(x=>x.cosine)
   const first=mean(vals.map(x=>x[0]))
   line(b,'A  ·  '+first.toFixed(3)+'  —  '+r.caption)
   if(r.alternative){
    const second=mean(vals.map(x=>x[1]));line(b,'B  ·  '+second.toFixed(3)+'  —  '+r.alternative)
    line(b,Math.abs(first-second)<.01?'Both captions scored similarly.':(first>second?'A':'B')+' is a closer visual match.','note')
   }
   line(b,'CLIP similarity ranges from −1 to 1. Higher is closer. A visual match cannot confirm identity, date or location.')
  }
 }
 if(r.audio){
  const a=section('Voice screening'),scores=r.audio.windows.map(x=>x.spoof).filter(x=>x!=null)
  if(scores.length){
   const avg=mean(scores)
   metric(add(a,'div','','metrics'),'Mean synthetic speech score',avg.toFixed(1)+'%')
   line(a,avg>=20?'Review the recording. The mean reached the experimental 20% review threshold.':'Below the 20% review threshold. Synthetic speech can still be missed.','note')
  }
  for(const w of r.audio.windows){
   const label=w.start+'–'+w.end+' s · '+w.speech+'% speech'
   if(w.spoof==null)line(a,label+' · skipped')
   else bar(a,label,w.spoof)
  }
  line(a,r.audio.note+' Up to four windows from the first minute are screened.')
  if(scores.length)line(a,'In a small test, 12 of 25 synthetic clips were missed and 7 of 25 real clips were flagged.')
 }
 if(r.text){
  const a=section('Claim compared with your passage')
  line(a,r.reference)
  for(const key of ['Supports','Neutral','Contradicts'])bar(a,key,r.text[key])
  line(a,'This compares the wording with your reference. Verify that the reference itself is trustworthy.')
 }
 if(r.web){
  const a=section('Published fact checks')
  if(r.web.queries.length)line(a,'Search terms — '+r.web.queries.join(' / '))
  for(const error of r.web.errors)line(a,error,'hint')
  if(!r.web.sources.length)line(a,'No matching results retrieved. Try a name or topic. Absence of results does not establish truth.')
  else line(a,'Related articles only. The model compares excerpts, which may quote a false claim before correcting it. Open each source to check its conclusion.')
  for(const row of r.web.sources){
   const box=add(a,'div','','source')
   line(box,row.publisher+'  ·  '+row.date)
   const anchor=add(box,'a',row.title);anchor.href=row.url;anchor.target='_blank';anchor.rel='noopener noreferrer'
   blocks.push({text:row.title},{text:row.url})
   line(box,row.excerpt)
   if(row.relation)line(box,'Excerpt comparison — '+Object.entries(row.relation).map(([k,v])=>k+' '+v+'%').join('  ·  '))
  }
 }
 if(r.sha256){const d=add(out,'details');add(d,'summary','File fingerprint · SHA-256');line(d,r.sha256);blocks.at(-1).text='File SHA-256  ·  '+r.sha256}
 line(out,'Research screening only. Confirm the original source and context before drawing conclusions.','note')
}
form.onsubmit=async e=>{
 e.preventDefault();fields()
 const data=new FormData(form)
 if($('media').files[0]?.size>=80*1024**2){$('error').textContent='Choose a file under 80 MB.';return}
 if($('visualFields').hidden)for(const k of ['heat','alternative','caption','portrait'])data.delete(k)
 if($('translation').hidden)data.delete('caption')
 const save=$('remember').checked
 resetView();busy(true);out.replaceChildren()
 add(out,'div','','loading')
 const prompt=add(out,'p','Checking evidence…')
 const start=Date.now(),ticker=setInterval(()=>prompt.textContent='Checking evidence · '+Math.round((Date.now()-start)/1000)+' s. Loading models and reviewing samples may take a minute.',1000)
 if(innerWidth<785)$('report').scrollIntoView()
 try{
  const resp=await fetch('/analyze',{method:'POST',body:data})
  const r=await resp.json()
  if(!resp.ok)throw Error(r.error)
  show(r)
  if(save){
   try{await store('add',r);await refresh()}catch(err){add(out,'p','This browser could not save your result. Download a copy.','hint')}
  }
 }catch(e){$('error').textContent=e.message;out.textContent='Analysis incomplete. '+e.message}
 finally{clearInterval(ticker);busy(false)}
}
function download(blob,name){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
$('download').onclick=()=>download(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}),'Veriscope.json')
$('pdf').onclick=async()=>{
 $('pdf').disabled=true
 try{download(await makePDF(blocks.slice()),'Veriscope.pdf')}
 catch(err){add(out,'p','PDF export failed. '+err.message,'hint')}
 finally{$('pdf').disabled=false}
}
function panel(history){
 $('workspace').hidden=history;$('history').hidden=!history
 $('desk').classList.toggle('on',!history);$('past').classList.toggle('on',history)
}
$('desk').onclick=()=>panel(false)
$('past').onclick=()=>{panel(true);refresh()}
function store(method,arg){
 return new Promise((resolve,reject)=>{
  if(!db){reject(Error('Storage unavailable.'));return}
  const tx=db.transaction('reports',method==='getAll'?'readonly':'readwrite')
  const req=tx.objectStore('reports')[method](...arg===undefined?[]:[arg])
  tx.oncomplete=()=>resolve(req.result);tx.onabort=()=>reject(tx.error)
 })
}
async function refresh(){
 const root=$('items')
 try{
  const rows=await store('getAll')
  root.replaceChildren();$('count').textContent=rows.length;$('purge').disabled=!rows.length
  if(!rows.length)add(root,'p','No saved reviews yet. Enable “Save results in this browser” for an analysis.')
  for(const r of rows.reverse()){
   const a=add(root,'article','','row'),title=add(a,'div')
   add(title,'strong',r.filename||r.claim.slice(0,80));add(title,'p',new Date(r.time).toLocaleString()+' · '+r.kind)
   const tools=add(a,'div','','row')
   add(tools,'button','Open').onclick=()=>{form.reset();panel(false);show(r);$('report').scrollIntoView()}
   add(tools,'button','Delete').onclick=async()=>{await store('delete',r.id);refresh()}
  }
 }catch(err){root.textContent='History unavailable. Allow local storage or download a report.'}
}
$('purge').onclick=async()=>{if(confirm('Delete all saved analyses in this browser?')){await store('clear');refresh()}}
try{
 const init=indexedDB.open('veriscope2',1)
 init.onupgradeneeded=()=>init.result.createObjectStore('reports',{keyPath:'id',autoIncrement:true})
 init.onsuccess=()=>{db=init.result;refresh()}
}catch(err){$('remember').disabled=true}
resetView();fields()
