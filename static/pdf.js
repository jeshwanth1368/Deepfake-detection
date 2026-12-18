// Raster pages preserve the browser's Telugu and Hindi text shaping.
async function makePDF(blocks){
 const c=document.createElement('canvas');c.width=1240;c.height=1754
 const g=c.getContext('2d'),pages=[]
 let y=0
 function paint(text,x,y,size,bold=false,color='#192e4a'){
  g.fillStyle=color;g.font=(bold?'bold ':'')+size+'px "Segoe UI", sans-serif';g.fillText(text,x,y)
 }
 function start(){
  g.fillStyle='#ffffff';g.fillRect(0,0,c.width,c.height)
  paint('Veriscope',82,92,40,true,'#174ac3')
  paint('EVIDENCE REVIEW    /    '+(pages.length+1),847,90,21,true)
  g.fillStyle='#bac8df';g.fillRect(82,124,1076,2);g.fillRect(82,1636,1076,2)
  paint('Experimental model outputs    /    Verify sources independently',82,1685,22)
  y=184
 }
 function finish(){pages.push(Uint8Array.from(atob(c.toDataURL('image/jpeg',.91).split(',')[1]),ch=>ch.charCodeAt(0)))}
 function space(h){if(y+h>1615){finish();start()}}
 function paragraph(text,size,bold){
  const font=(bold?'bold ':'')+size+'px "Segoe UI", sans-serif'
  let line=''
  function emit(){
   space(size+13);paint(line,82,y,size,bold,bold?'#184abb':'#172d48');y+=size+13;line=''
  }
  for(const s of String(text).replace(/\s+/g,' ').split(' ')){
   g.font=font
   if(line&&g.measureText(line+' '+s).width>1065)emit()
   g.font=font
   if(g.measureText(s).width>1065){
    for(const ch of s){
     g.font=font
     if(g.measureText(line+ch).width>1065)emit()
     line+=ch
    }
   }else line+=(line?' ':'')+s
  }
  if(line)emit()
  y+=9
 }
 start()
 for(const b of blocks){
  if(b.title){space(136);y+=14;paragraph(b.title,33,true)}
  else if(b.image){
   const im=new Image();im.src='data:image/jpeg;base64,'+b.image;await im.decode()
   const ratio=Math.min(740/im.width,300/im.height),h=im.height*ratio
   space(h+96);g.drawImage(im,82,y-12,im.width*ratio,h);y+=h+25;paragraph(b.label,23,false)
  }else if(b.text)paragraph(b.text,26,false)
 }
 finish()
 const enc=new TextEncoder(),parts=[],offsets=[0];let length=0
 function push(b){const bytes=typeof b==='string'?enc.encode(b):b;parts.push(bytes);length+=bytes.length}
 function obj(i,s){offsets[i]=length;push(i+' 0 obj\n'+s)}
 push('%PDF-1.4\n%VS02\n')
 obj(1,'<< /Type /Catalog /Pages 2 0 R >>\nendobj\n')
 obj(2,'<< /Type /Pages /Count '+pages.length+' /Kids ['+pages.map((_,i)=>(3+i*3)+' 0 R').join(' ')+'] >>\nendobj\n')
 pages.forEach((jpg,i)=>{
  const n=3+i*3
  obj(n,'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /Im '+(n+1)+' 0 R >> >> /Contents '+(n+2)+' 0 R >>\nendobj\n')
  obj(n+1,'<< /Type /XObject /Subtype /Image /Width 1240 /Height 1754 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+jpg.length+' >>\nstream\n')
  push(jpg);push('\nendstream\nendobj\n')
  const cmd='q 595 0 0 842 0 0 cm /Im Do Q\n'
  obj(n+2,'<< /Length '+cmd.length+' >>\nstream\n'+cmd+'endstream\nendobj\n')
 })
 const index=length
 push('xref\n0 '+offsets.length+'\n0000000000 65535 f \n')
 for(const off of offsets.slice(1))push(String(off).padStart(10,'0')+' 00000 n \n')
 push('trailer\n<< /Size '+offsets.length+' /Root 1 0 R >>\nstartxref\n'+index+'\n%%EOF\n')
 return new Blob(parts,{type:'application/pdf'})
}
