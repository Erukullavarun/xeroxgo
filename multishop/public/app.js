const app=document.querySelector('#app'), error=document.querySelector('#error');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const $=id=>document.getElementById(id);
async function api(path,data,method=data===undefined?'GET':'POST'){let opt={method};if(data instanceof FormData)opt.body=data;else if(data!==undefined){opt.headers={'Content-Type':'application/json'};opt.body=JSON.stringify(data)}const r=await fetch(path,opt);const j=await r.json();if(!r.ok){const err=Error(j.detail||'Request failed');err.status=r.status;throw err}return j}
function fail(e){error.textContent=e.message||e}
function task(f){return async e=>{e?.preventDefault();error.textContent='';try{await f(e)}catch(e){fail(e)}}}
const pretty={waiting:'Waiting for approval',approved:'Approved · printer queue',claimed:'Processing',demo_printed:'Demo printed (no paper)',sent_to_printer:'Sent to printer · confirm collection',ready:'Ready for collection (demo)',review:'Check at counter',cancelled:'Cancelled',expired:'Expired',preview:'Preview not submitted'};
function showThumbnails(t,el){el.innerHTML=t.map(x=>'<img alt="Prepared print sheet" src="data:image/jpeg;base64,'+x+'">').join('')}
function auth(mode='login'){
  const login=mode!=='register';
  app.innerHTML='<div class="hero auth-hero"><h1>Xerox Go</h1><p>Give customers a QR code and manage every print request from your phone or PC.</p></div><form id="authForm" class="card auth-card"><h2>'+(login?'Login':'Register account')+'</h2>'+(!login?'<label>Shop name<input name="name" required maxlength="60" autocomplete="organization"></label>':'')+'<label>Email<input name="email" type="email" autocomplete="username" required></label><label>Password<input name="password" type="password" '+(login?'autocomplete="current-password"':'autocomplete="new-password" minlength="12"')+' required></label><button class="auth-submit">'+(login?'Login':'Register account')+'</button><p class="auth-switch">'+(login?'New to Xerox Go?':'Already registered?')+' <button type="button" id="switchAuth" class="text-button">'+(login?'Register account':'Login')+'</button></p></form>';
  $('authForm').onsubmit=task(async e=>{await api('/api/'+(login?'login':'register'),Object.fromEntries(new FormData(e.target)));location.href='/owner'});
  $('switchAuth').onclick=()=>{error.textContent='';auth(login?'register':'login')};
}
let lastWaiting=new Set(), initial=true;
function shopInitials(name){return name.trim().split(/\s+/).slice(0,2).map(w=>Array.from(w)[0]||'').join('').toUpperCase()||'XG'}
async function downloadCounterCard(data){
 const qr=$('shopQr');await qr.decode();const canvas=document.createElement('canvas');canvas.width=1080;canvas.height=1480;const c=canvas.getContext('2d');
 c.fillStyle='#f2f7f5';c.fillRect(0,0,1080,1480);c.fillStyle='#146b68';c.fillRect(0,0,1080,20);c.textAlign='center';
 c.fillStyle='#146b68';c.beginPath();c.roundRect(480,66,120,120,27);c.fill();c.fillStyle='#fff';c.font='bold 49px system-ui';c.fillText(shopInitials(data.name),540,143);
 if(data.logo){const logo=new Image();logo.src='data:image/png;base64,'+data.logo;try{await logo.decode();const f=Math.min(120/logo.width,120/logo.height);c.fillStyle='#fff';c.fillRect(480,66,120,120);c.drawImage(logo,540-logo.width*f/2,126-logo.height*f/2,logo.width*f,logo.height*f)}catch{}}
 c.fillStyle='#142638';let size=64;do{c.font='bold '+size+'px system-ui';size-=2}while(c.measureText(data.name).width>980&&size>22);c.fillText(data.name,540,263,980);
 c.fillStyle='#146b68';c.font='bold 43px system-ui';c.fillText('Scan to print',540,342);c.fillStyle='#506477';c.font='29px system-ui';c.fillText('Use your phone camera · No app required',540,395);
 c.fillStyle='#fff';c.beginPath();c.roundRect(140,455,800,800,38);c.fill();const scale=Math.max(1,Math.floor(720/qr.naturalWidth)),q=qr.naturalWidth*scale;c.imageSmoothingEnabled=false;c.drawImage(qr,540-q/2,855-q/2,q,q);
 c.fillStyle='#142638';c.font='bold 29px system-ui';c.fillText('Upload  •  Preview  •  Send to shop',540,1310);
 c.fillStyle='#506477';c.font='25px system-ui';c.fillText('Developed by Brandova Solutions',540,1380);c.fillStyle='#146b68';c.font='bold 28px system-ui';c.fillText('@brandova_solutions_',540,1421);
 canvas.toBlob(blob=>{if(!blob)return;const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='xeroxgo-counter-card.png';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)},'image/png');
}
async function owner(){const data=await api('/api/owner');app.innerHTML='<h1>'+esc(data.name)+'</h1><p>Manage incoming requests · Cash at counter</p><div class="row"><div class="card"><h2>Customer QR</h2><p>Scan or share your shop link.</p><div class="counter-card"><div class="counter-logo">'+(data.logo?'<img src="data:image/png;base64,'+data.logo+'" alt="Shop logo">':esc(shopInitials(data.name)))+'</div><strong class="counter-name">'+esc(data.name)+'</strong><h3>Scan to print</h3><p>Use your phone camera · No app required</p><img id="shopQr" class="qr" src="/api/owner/qr" alt="Shop QR code"><p class="counter-credit">Developed by Brandova Solutions<br><a href="https://www.instagram.com/brandova_solutions_/" target="_blank" rel="noopener">@brandova_solutions_</a></p></div><div class="actions"><button id="downloadCard">Download QR card</button><a class="secondary" download="shop-qr.png" href="/api/owner/qr">QR only</a><a href="'+esc(data.customer_path||('/s/'+data.slug))+'">Open shop</a></div></div><div class="card"><h2>Printer connection</h2><span class="badge" id="connection">'+(data.agent_online?(data.agent_kind==='live'?'Windows agent connected':'Demo agent connected'):'Agent offline')+'</span><p id="printerNotice">'+(data.live_print_enabled?'Pair the Windows agent, then select an available printer.':'Demo only. Physical printer connection is disabled.')+'</p><button id="pair">Pair demo agent</button><button id="pairLive" class="secondary" '+(data.live_print_enabled?'':'hidden')+'>Pair Windows agent</button><label id="printerLabel" hidden>Choose printer<select id="printerSelect"></select></label><p id="key" class="mono"></p><label>Shop logo<input type="file" id="logo" accept="image/*"></label><div class="actions"><button class="secondary" id="notify">Enable phone alerts</button><button class="secondary" id="logout">Logout</button></div></div></div><div class="card"><h2>Print requests <span id="count" class="badge"></span></h2><div id="queue"></div><div class="previews" id="review"></div></div>'; $('downloadCard').onclick=task(()=>downloadCounterCard(data));$('pair').onclick=task(async()=>{$('key').textContent=(await api('/api/owner/pair',{})).agent_key});$('pairLive').onclick=task(async()=>{$('key').textContent=(await api('/api/owner/pair-live',{})).agent_key});$('printerSelect').onchange=task(async()=>{if($('printerSelect').value)await api('/api/owner/select-printer',{printer:$('printerSelect').value})});$('logout').onclick=task(async()=>{await api('/api/logout',{});location.href='/'});$('notify').onclick=task(async()=>{if(!('Notification'in window))throw Error('Notifications unavailable on this browser.');const p=await Notification.requestPermission();$('notify').textContent=p==='granted'?'Phone alerts enabled while open':'Permission not granted'});$('logo').onchange=task(async e=>{const f=e.target.files[0];if(!f||f.size>250000)throw Error('Choose a logo under 250 KB');const b=await new Promise((ok,err)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=err;r.readAsDataURL(f)});await api('/api/owner/logo',{logo:b});location.reload()});async function refresh(){const d=await api('/api/owner');$('connection').textContent=d.agent_online?(d.agent_kind==='live'?'Windows agent connected':'Demo agent connected'):'Agent offline';$('printerLabel').hidden=!d.live_print_enabled||d.agent_kind!=='live';const select=$('printerSelect');const options=JSON.stringify(d.printers||[]);if(select.dataset.options!==options){select.replaceChildren(new Option('Select printer',''),...(d.printers||[]).map(n=>new Option(n,n)));select.dataset.options=options}if(document.activeElement!==select)select.value=d.selected_printer||'';const w=d.jobs.filter(j=>j.state==='waiting');$('count').textContent=w.length+' new';const newJobs=w.filter(j=>!lastWaiting.has(j.id));if(!initial&&newJobs.length&&window.Notification?.permission==='granted')try{new Notification('New Xerox Go request',{body:newJobs.length+' new order(s) waiting'})}catch{}initial=false;lastWaiting=new Set(w.map(j=>j.id));$('queue').innerHTML=d.jobs.length?d.jobs.map(j=>'<article class="job"><div><strong>Order '+esc(j.id.slice(0,8))+'</strong> <span class="badge">'+esc(pretty[j.state]||j.state)+'</span><p>'+j.pages+' sheets × '+j.settings.copies+' copies · '+esc(j.settings.paper)+' · '+esc(j.settings.color)+'</p></div><div class="actions">'+(j.preview_available?'<button class="secondary" data-preview="'+j.id+'">Preview</button>':'')+(j.state==='waiting'?'<button data-action="print" data-id="'+j.id+'">Print</button><button class="secondary" data-action="cancel" data-id="'+j.id+'">Cancel</button>':(j.state==='demo_printed'||j.state==='sent_to_printer')?'<button data-action="ready" data-id="'+j.id+'">Ready</button>':'')+'</div></article>').join(''):'<p>No requests yet. Share the shop QR to begin.</p>';document.querySelectorAll('[data-preview]').forEach(b=>b.onclick=task(async()=>showThumbnails((await api('/api/owner/job/'+b.dataset.preview+'/preview')).thumbnails,$('review'))));document.querySelectorAll('[data-action]').forEach(b=>b.onclick=task(async()=>{b.disabled=true;try{await api('/api/owner/job/'+b.dataset.id+'/'+b.dataset.action,{});await refresh()}finally{b.disabled=false}}))}await refresh();setInterval(()=>refresh().catch(fail),3000)}
const MB=1024*1024;
async function compressPrintPhoto(file,mode,quality){
 // Keep document scans and PDFs unchanged, and original quality is opt-in.
 if(mode==='documents'||quality==='original'||!/^image\/(jpeg|png|webp)$/i.test(file.type)||typeof createImageBitmap!=='function')return file;
 let bitmap,canvas;
 try{
  bitmap=await createImageBitmap(file,{imageOrientation:'from-image'});
  if(!bitmap.width||!bitmap.height||bitmap.width*bitmap.height>25000000)throw Error('Photo resolution is too large. Select a smaller photo.');
  const scale=Math.min(1,2400/Math.max(bitmap.width,bitmap.height));
  if(scale===1&&file.size<=200000)return file;
  canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  const ctx=canvas.getContext('2d',{alpha:false});if(!ctx)return file;
  ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
  const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.84));
  if(!blob||blob.size>=file.size)return file;
  return new File([blob],file.name.replace(/\.[^.]+$/,'')+'.jpg',{type:'image/jpeg',lastModified:file.lastModified});
 }finally{bitmap?.close();if(canvas){canvas.width=1;canvas.height=1}}
}
async function prepareUpload(files,mode,quality,progress){
 const result=[];let total=0;
 for(let i=0;i<files.length;i++){
  progress('Preparing file '+(i+1)+' of '+files.length+'…');
  let file=await compressPrintPhoto(files[i],mode,quality);
  if(!file.size||file.size>10*MB)throw Error('A prepared file exceeds 10 MB. Choose a smaller file or Standard photo quality.');
  total+=file.size;if(total>20*MB)throw Error('Total upload exceeds 20 MB. Split this print order.');
  result.push(file)
 }return result
}
async function previewWithBackoff(path,fd,progress,stillCurrent){
 for(let attempt=0;attempt<4;attempt++){
  if(!stillCurrent())return null;
  try{return await api(path,fd)}catch(e){
   if(e.status!==429||e.message!=='Preview station busy. Try again shortly.'||attempt===3)throw e;
   progress('Print preview is busy. Waiting before retry '+(attempt+1)+' of 3…');
   await new Promise(resolve=>setTimeout(resolve,1500*Math.pow(2,attempt)+Math.random()*500));
  }
 }
}
const isDocument=f=>f.type==='application/pdf'||/\.(pdf|txt|csv|docx|xlsx|pptx)$/i.test(f.name);
async function customer(slug){let files=[],adjust=[],ticket,mode='documents';const s=await api('/api/shop/'+slug);const documentAccept='.pdf,.png,.jpg,.jpeg,.webp,.txt,.csv'+(s.office_enabled?',.docx,.xlsx,.pptx':'');const documentHint='PDF, images, UTF-8 TXT and CSV (plain text). '+(s.office_enabled?'Macro-free DOCX, XLSX and PPTX.':'Office documents: export to PDF first.');app.innerHTML='<h1>'+(s.logo?'<img class="brandlogo" src="data:image/png;base64,'+s.logo+'"> ':'')+esc(s.name)+'</h1><p>Upload, customise, preview and send your print request. Pay cash at the counter.</p><div class="card"><h2>Choose what to print</h2><div class="mode-grid"><button type="button" class="mode-button active" data-mode="documents"><strong>Print documents</strong><small>PDF and scanned pages</small></button><button type="button" class="mode-button" data-mode="photos"><strong>Print photos</strong><small>Full page or custom size</small></button><button type="button" class="mode-button" data-mode="collage"><strong>Create collage</strong><small>Up to six items per sheet</small></button></div></div><div class="card"><h2>1. Select files</h2><input id="files" type="file" multiple accept="'+documentAccept+'"><label id="cameraLabel" class="camera-label">Take a document or photo picture<input id="camera" type="file" accept="image/*" capture="environment"></label><p id="filehelp">'+documentHint+'</p><section id="sheetGuide" hidden><h3>Edit photos on the sheet</h3><p id="sheetSummary"></p><div class="sheet-layouts" id="sheets"></div><div id="sheetControls"></div></section><h3 id="editorLabel" hidden>Adjust individual photos</h3><div id="edit" class="editor"></div><h2>2. Print settings</h2><div class="row"><label>Paper size<input id="paper" value="A4" readonly></label><label id="perLabel">Per sheet<select id="per"><option>1</option><option>2</option><option>3</option><option>4</option><option>6</option></select></label><label id="qualityLabel">Photo upload quality<select id="quality"><option value="standard">Standard (smaller upload)</option><option value="original">Original (larger upload)</option></select></label><label>Colour<select id="color"><option value="mono">Black & white</option><option value="color">Colour</option></select></label><label>Orientation<select id="orientation"><option>portrait</option><option>landscape</option></select></label><label>Copies<input id="copies" type="number" min="1" max="5" value="1"></label></div><div id="passportSettings" class="row" hidden><label>Photo size<select id="passportPreset"><option value="35x45">35 × 45 mm</option><option value="50x50">50 × 50 mm</option><option value="custom">Custom size</option></select></label><label>Width (mm)<input id="passportWidth" type="number" min="15" max="100" value="35"></label><label>Height (mm)<input id="passportHeight" type="number" min="15" max="150" value="45"></label><label>Photos<input id="passportCount" type="number" min="1" max="24" value="6"></label></div><p id="qualityHint">Documents and scans retain the original file. Photo modes can compress before upload.</p><button id="prepare">Preview & print</button><p id="uploadProgress" aria-live="polite"></p><div id="preview" hidden><h2>3. Verify your preview</h2><p id="actualSheets"></p><div class="previews" id="thumbs"></div><button id="submit">Send print request</button></div></div><div class="card"><h2>Track your order</h2><label>Private tracking ID<input id="track" autocomplete="off"></label><button id="tracking">Check status</button><p id="result"></p></div>';
function addFiles(selected){const incoming=[...selected];if(mode==='passport'){files=incoming.slice(0,1);adjust=[]}else{files=files.concat(incoming).slice(0,12)};while(adjust.length<files.length)adjust.push({fit:mode==='passport'?'fill':'fit',zoom:1,x:0,y:0,pages:'all',rotate:0});$('preview').hidden=true;drawEditors()}
$('files').onchange=()=>{addFiles($('files').files);$('files').value=''};
$('camera').onchange=()=>{addFiles($('camera').files);$('camera').value=''};
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;document.querySelectorAll('[data-mode]').forEach(x=>x.classList.toggle('active',x===b));if(mode!=='documents'){const keep=files.map((file,i)=>({file,a:adjust[i]})).filter(x=>!isDocument(x.file));const selected=mode==='passport'?keep.slice(0,1):keep;files=selected.map(x=>x.file);adjust=selected.map(x=>x.a)}$('files').value='';$('files').multiple=mode!=='passport';$('files').accept=mode==='documents'?documentAccept:'.png,.jpg,.jpeg,.webp';$('per').value=mode==='collage'?'6':'1';$('perLabel').hidden=mode==='passport';$('passportSettings').hidden=mode!=='passport';$('filehelp').textContent=mode==='documents'?documentHint:mode==='passport'?'Choose one photo. The final preview uses the selected physical photo size.':'Choose photos from your phone or camera.';$('preview').hidden=true;drawEditors()});
$('passportPreset').onchange=()=>{const p=$('passportPreset').value;if(p!=='custom'){const [w,h]=p.split('x');$('passportWidth').value=w;$('passportHeight').value=h}};
const guideUrls=new WeakMap();
function imageURL(file){if(!guideUrls.has(file))guideUrls.set(file,URL.createObjectURL(file));return guideUrls.get(file)}
let selectedPhoto=0, sheetViews=new Map();
function isSheetMode(){return mode!=='passport'&&files.length>0&&files.every(f=>!isDocument(f))}
function invalidate(){ticket=undefined;$('preview').hidden=true;$('submit').disabled=true}
function selectPhoto(index){selectedPhoto=index;for(const [i,v] of sheetViews)v.cell.classList.toggle('selected',i===index);drawSheetControls()}
function drawSheetControls(){
 const host=$('sheetControls');host.replaceChildren();if(!files[selectedPhoto]||!sheetViews.has(selectedPhoto))return;
 const i=selectedPhoto,a=adjust[i],v=sheetViews.get(i);
 host.innerHTML='<div class="inline-controls"><strong>Photo '+(i+1)+' · '+esc(files[i].name)+'</strong><div class="row"><label>Fit / fill<select id="inlineFit"><option value="fit">Fit to page</option><option value="fill">Fill page</option></select></label><label>Zoom<input id="inlineZoom" type="range" min=".2" max="3" step=".05"></label><label>Width in mm (optional)<input id="inlineWidth" type="number" min="1" step="1"></label><label>Rotate<select id="inlineRotate"><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label></div><div class="file-tools"><button type="button" id="inlinePrev">Move earlier</button><button type="button" id="inlineNext">Move later</button><button type="button" id="inlineReset">Reset</button><button type="button" id="inlineRemove">Remove</button></div></div>';
 $('inlineFit').value=a.fit;$('inlineZoom').value=a.zoom;$('inlineWidth').value=a.width_mm||'';$('inlineWidth').max=Math.floor(v.cw);$('inlineRotate').value=String(a.rotate||0);
 function update(){invalidate();v.redraw()}
 $('inlineFit').onchange=()=>{a.fit=$('inlineFit').value;delete a.width_mm;$('inlineWidth').value='';update()};
 $('inlineZoom').oninput=()=>{a.zoom=+$('inlineZoom').value;delete a.width_mm;$('inlineWidth').value='';update()};
 $('inlineWidth').onchange=()=>{const val=+$('inlineWidth').value;const ratio=v.ratio();const max=Math.min(v.cw,v.ch*ratio);if(val>0){a.width_mm=Math.max(1,Math.min(val,max));$('inlineWidth').value=+a.width_mm.toFixed(1)}else delete a.width_mm;update()};
 $('inlineRotate').onchange=()=>{a.rotate=+$('inlineRotate').value;delete a.width_mm;$('inlineWidth').value='';update()};
 $('inlineReset').onclick=()=>{Object.assign(a,{fit:'fit',zoom:1,x:0,y:0,rotate:0});delete a.width_mm;update();drawSheetControls()};
 function move(delta){const j=i+delta;if(j<0||j>=files.length)return;[files[i],files[j]]=[files[j],files[i]];[adjust[i],adjust[j]]=[adjust[j],adjust[i]];selectedPhoto=j;invalidate();drawEditors()}
 $('inlinePrev').disabled=i===0;$('inlineNext').disabled=i===files.length-1;$('inlinePrev').onclick=()=>move(-1);$('inlineNext').onclick=()=>move(1);$('inlineRemove').onclick=()=>{files.splice(i,1);adjust.splice(i,1);selectedPhoto=Math.max(0,Math.min(i,files.length-1));invalidate();drawEditors()};
}
function drawSheetGuide(){
 const section=$('sheetGuide'),container=$('sheets');container.replaceChildren();sheetViews.clear();
 const useSheet=isSheetMode();$('editorLabel').hidden=useSheet||!files.some(f=>!isDocument(f));
 if(!useSheet){section.hidden=true;return}section.hidden=false;
 const n=Number($('per').value),cols=n===1?1:2,rows=Math.ceil(n/cols),sizes={A4:[210,297],A5:[148,210],A6:[105,148],B5:[176,250],Letter:[215.9,279.4],Legal:[215.9,355.6],'4x6':[101.6,152.4]};
 let [w,h]=sizes[$('paper').value]||sizes.A4;if($('orientation').value==='landscape')[w,h]=[h,w];
 const cw=(w-10-(cols-1)*2)/cols,ch=(h-10-(rows-1)*2)/rows,pages=Math.ceil(files.length/n);
 $('sheetSummary').textContent=files.length+' photo'+(files.length===1?'':'s')+' · '+n+' per sheet · '+pages+' sheet'+(pages===1?'':'s')+'. Tap a photo, drag to position or pinch to resize.';
 selectedPhoto=Math.min(selectedPhoto,files.length-1);
 for(let p=0;p<pages;p++){
  const wrap=document.createElement('div');wrap.className='sheet-wrap';const label=document.createElement('strong');label.textContent='Sheet '+(p+1)+' of '+pages;
  const sheet=document.createElement('div');sheet.className='sheet-paper editable-sheet';sheet.style.aspectRatio=w+'/'+h;
  for(let k=0;k<n;k++){
   const index=p*n+k,cell=document.createElement('div');cell.className='sheet-cell';Object.assign(cell.style,{left:((5+(k%cols)*(cw+2))/w*100)+'%',top:((5+Math.floor(k/cols)*(ch+2))/h*100)+'%',width:(cw/w*100)+'%',height:(ch/h*100)+'%'});
   if(files[index]){
    const img=new Image(),a=adjust[index];img.src=imageURL(files[index]);img.alt='Photo '+(index+1);img.draggable=false;cell.tabIndex=0;cell.setAttribute('role','button');cell.setAttribute('aria-label','Edit photo '+(index+1));cell.dataset.photo=String(index);
    const badge=document.createElement('span');badge.textContent=String(index+1);cell.append(img,badge);
    const ratio=()=>{let r=img.naturalWidth/img.naturalHeight||1;return (a.rotate===90||a.rotate===270)?1/r:r};
    const redraw=()=>{if(!img.naturalWidth||!cell.clientWidth)return;const rotated=a.rotate===90||a.rotate===270,iw=rotated?img.naturalHeight:img.naturalWidth,ih=rotated?img.naturalWidth:img.naturalHeight;const px=cell.clientWidth/cw,py=cell.clientHeight/ch;
      let z=(a.fit==='fill'?Math.max:Math.min)(cw/iw,ch/ih)*a.zoom;
      if(a.width_mm){const max=Math.min(cw,ch*iw/ih);a.width_mm=Math.min(a.width_mm,max);z=a.width_mm/iw}
      Object.assign(img.style,{width:(img.naturalWidth*z*px)+'px',height:(img.naturalHeight*z*py)+'px',left:(50+a.x*100)+'%',top:(50+a.y*100)+'%',transform:'translate(-50%,-50%) rotate('+(a.rotate||0)+'deg)',filter:$('color').value==='mono'?'grayscale(1)':'none'});
    };
    const pointers=new Map();let dist=0;
    cell.onpointerdown=e=>{selectPhoto(index);cell.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.clientX,e.clientY]);if(pointers.size===2){const [u,v]=[...pointers.values()];dist=Math.hypot(u[0]-v[0],u[1]-v[1])}};
    cell.onpointermove=e=>{const old=pointers.get(e.pointerId);if(!old)return;pointers.set(e.pointerId,[e.clientX,e.clientY]);if(pointers.size===1){a.x=Math.max(-1,Math.min(1,a.x+(e.clientX-old[0])/cell.clientWidth));a.y=Math.max(-1,Math.min(1,a.y+(e.clientY-old[1])/cell.clientHeight))}else if(pointers.size===2){const [u,v]=[...pointers.values()],d=Math.hypot(u[0]-v[0],u[1]-v[1]);if(dist>0){a.zoom=Math.max(.2,Math.min(3,a.zoom*d/dist));delete a.width_mm;$('inlineWidth').value='';$('inlineZoom').value=a.zoom}dist=d}invalidate();redraw()};
    cell.onpointerup=cell.onpointercancel=e=>{pointers.delete(e.pointerId);dist=0};cell.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();selectPhoto(index)}};
    sheetViews.set(index,{cell,cw,ch,ratio,redraw});img.onload=redraw;requestAnimationFrame(redraw);
   }sheet.append(cell)
  }wrap.append(label,sheet);container.append(wrap)
 }
 selectPhoto(selectedPhoto)
}
let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{for(const v of sheetViews.values())v.redraw()},80)});
function drawEditors(){$('qualityLabel').hidden=mode==='documents';drawSheetGuide();const el=$('edit');el.replaceChildren();if(isSheetMode())return;files.forEach((f,i)=>{const box=document.createElement('div');box.className='filebox';const a=adjust[i];box.innerHTML='<strong>'+esc(f.name)+'</strong><div class="file-tools"><button type="button" data-move="-1">↑</button><button type="button" data-move="1">↓</button><button type="button" data-remove>Remove</button></div>';box.querySelector('[data-remove]').onclick=()=>{files.splice(i,1);adjust.splice(i,1);$('preview').hidden=true;drawEditors()};box.querySelectorAll('[data-move]').forEach(b=>b.onclick=()=>{const j=i+Number(b.dataset.move);if(j>=0&&j<files.length){[files[i],files[j]]=[files[j],files[i]];[adjust[i],adjust[j]]=[adjust[j],adjust[i]];$('preview').hidden=true;drawEditors()}});if(isDocument(f)){const label=document.createElement('label');label.innerHTML='Page range<input placeholder="all or 1-3,5">';label.querySelector('input').oninput=e=>a.pages=e.target.value||'all';box.append(label)}else{const frame=document.createElement('div');frame.className='frame';const im=new Image();im.src=URL.createObjectURL(f);frame.append(im);box.append(frame);const controls=document.createElement('div');controls.innerHTML='<label>Fit / fill<select><option value="fit">Fit to page</option><option value="fill">Fill page</option></select></label><label>Zoom<input type="range" min=".2" max="3" step=".05" value="1"></label><label>Width (mm, optional)<input type="number" min="1" max="200"></label><label>Rotate<select><option value="0">0°</option><option value="90">90°</option><option value="180">180°</option><option value="270">270°</option></select></label>';box.append(controls);const [fit,zoom,mm,rotation]=controls.querySelectorAll('select,input');const redraw=()=>{if(!im.naturalWidth)return;const w=frame.clientWidth,h=frame.clientHeight;const scale=(a.fit==='fill'?Math.max:Math.min)(w/im.naturalWidth,h/im.naturalHeight)*a.zoom;im.style.width=im.naturalWidth*scale+'px';im.style.height=im.naturalHeight*scale+'px';im.style.left=(w-im.naturalWidth*scale)/2+a.x*w+'px';im.style.top=(h-im.naturalHeight*scale)/2+a.y*h+'px'};im.onload=redraw;new ResizeObserver(redraw).observe(frame);fit.value=a.fit;zoom.value=a.zoom;fit.onchange=()=>{a.fit=fit.value;redraw();drawSheetGuide();$('preview').hidden=true};zoom.oninput=()=>{a.zoom=+zoom.value;redraw();drawSheetGuide();$('preview').hidden=true};mm.oninput=()=>{a.width_mm=mm.value?+mm.value:undefined;$('preview').hidden=true};rotation.value=String(a.rotate||0);rotation.onchange=()=>{a.rotate=+rotation.value;im.style.transform='rotate('+a.rotate+'deg)';drawSheetGuide();$('preview').hidden=true};const pointers=new Map();let dist=0;frame.onpointerdown=e=>{frame.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.clientX,e.clientY]);if(pointers.size===2){const [p,q]=[...pointers.values()];dist=Math.hypot(p[0]-q[0],p[1]-q[1])}};frame.onpointermove=e=>{const old=pointers.get(e.pointerId);if(!old)return;pointers.set(e.pointerId,[e.clientX,e.clientY]);if(pointers.size===1){a.x=Math.max(-1,Math.min(1,a.x+(e.clientX-old[0])/frame.clientWidth));a.y=Math.max(-1,Math.min(1,a.y+(e.clientY-old[1])/frame.clientHeight))}else if(pointers.size===2){const [p,q]=[...pointers.values()];const d=Math.hypot(p[0]-q[0],p[1]-q[1]);if(dist>0)a.zoom=Math.max(.2,Math.min(3,a.zoom*d/dist));dist=d;zoom.value=a.zoom}$('preview').hidden=true;redraw()};frame.onpointerup=frame.onpointercancel=e=>{pointers.delete(e.pointerId);dist=0;drawSheetGuide()}}el.append(box)})}
$('qualityLabel').hidden=true;
for(const id of ['paper','per','color','orientation','copies','passportWidth','passportHeight','passportCount','passportPreset','quality'])$(id).addEventListener('change',()=>{invalidate();drawSheetGuide()});
function snapshotSettings(){return {paper:$('paper').value,per_sheet:+$('per').value,color:$('color').value,orientation:$('orientation').value,copies:+$('copies').value,mode,photo_count:+$('passportCount').value,photo_width:+$('passportWidth').value,photo_height:+$('passportHeight').value}}
$('prepare').onclick=task(async()=>{
 const b=$('prepare'),progress=$('uploadProgress');if(!files.length)throw Error('Choose files first.');
 b.disabled=true;invalidate();const selected=files.slice(),settings=snapshotSettings(),adjustments=JSON.stringify(adjust),quality=$('quality').value;
 const current=()=>JSON.stringify(snapshotSettings())===JSON.stringify(settings)&&JSON.stringify(adjust)===adjustments&&$('quality').value===quality&&selected.length===files.length&&selected.every((f,i)=>f===files[i]);
 const status=message=>{progress.textContent=message};
 try{
  const prepared=await prepareUpload(selected,mode,quality,status);if(!current()){status('Settings changed. Prepare again.');return}
  const before=selected.reduce((n,f)=>n+f.size,0),after=prepared.reduce((n,f)=>n+f.size,0);
  const summary=(v)=>(v/MB).toFixed(2)+' MB';
  status('Uploading '+summary(after)+(after<before?' (was '+summary(before)+')':'')+'…');
  const fd=new FormData();for(const f of prepared)fd.append('files',f);
  fd.append('settings',JSON.stringify(settings));fd.append('adjustments',adjustments);
  const j=await previewWithBackoff('/api/shop/'+slug+'/preview',fd,status,current);
  if(!j||!current()){status('Settings changed. Prepare again.');return}
  ticket=j.tracking;$('actualSheets').textContent=j.pages+' prepared sheet'+(j.pages===1?'':'s')+' × '+j.settings.copies+' copies';
  showThumbnails(j.thumbnails,$('thumbs'));$('preview').hidden=false;$('submit').disabled=false;
  status('Preview ready · Uploaded '+summary(after)+(after<before?' (saved '+Math.round((1-after/before)*100)+'%)':''));
  $('preview').scrollIntoView({behavior:'smooth'})
 }catch(e){status('Preview not ready. Your files are still selected.');throw e}finally{b.disabled=false}
});$('submit').onclick=task(async()=>{const j=await api('/api/shop/'+slug+'/submit',{tracking:ticket});$('track').value=ticket;$('result').textContent='Order sent. Save tracking ID: '+ticket+' · '+pretty[j.state];$('submit').disabled=true});$('tracking').onclick=task(async()=>{const j=await api('/api/shop/'+slug+'/track',{tracking:$('track').value.trim()});$('result').textContent=pretty[j.state]||j.state})}
const route=location.pathname.split('/');if(route[1]==='s')customer(route[2]).catch(fail);else owner().catch(()=>auth());

