"use strict";
const root=document.documentElement;
const pl=root.lang==='pl';
const labels=pl?{wait:'Pobieranie i sprawdzanie archiwum…',check:'Sprawdzanie sumy SHA-256…',done:'Archiwum zweryfikowane. Pobieranie uruchomione.',error:'Nie udało się pobrać zweryfikowanego archiwum. Spróbuj ponownie albo sprawdź wydania GitHub.'}:{wait:'Downloading and checking the archive…',check:'Verifying SHA-256…',done:'Archive verified. Download started.',error:'Verified download failed. Try again or check GitHub Releases.'};
const hex=bytes=>Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
async function verifiedDownload(){
 const button=document.querySelector('#download-button'),status=document.querySelector('#download-status'),progress=document.querySelector('#download-progress');
 if(!button||button.disabled)return;button.disabled=true;progress.hidden=false;progress.value=0;status.textContent=labels.wait;
 try{
  const response=await fetch('downloads/manifest.json',{cache:'no-store'});if(!response.ok)throw Error('manifest');const m=await response.json();
  if(!Array.isArray(m.parts)||m.parts.length<1||m.parts.length>40||m.bytes<1||m.bytes>100000000||!/^TechDrawStudio_[0-9.]+_MOD\.zip$/.test(m.filename))throw Error('manifest');
  if(!crypto.subtle)throw Error('SHA-256 unavailable');const bytes=new Uint8Array(m.bytes);let offset=0;
  for(const p of m.parts){if(!/^parts\/part-[0-9]+\.bin$/.test(p.file))throw Error('path');const res=await fetch('downloads/'+p.file);if(!res.ok)throw Error('part');const part=await res.arrayBuffer();if(part.byteLength!==p.bytes||hex(await crypto.subtle.digest('SHA-256',part))!==p.sha256||offset+part.byteLength>bytes.length)throw Error('part checksum');bytes.set(new Uint8Array(part),offset);offset+=part.byteLength;progress.value=offset/m.bytes;}
  status.textContent=labels.check;if(offset!==m.bytes||hex(await crypto.subtle.digest('SHA-256',bytes))!==m.sha256)throw Error('checksum');
  const url=URL.createObjectURL(new Blob([bytes],{type:'application/zip'})),a=document.createElement('a');a.href=url;a.download=m.filename;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);status.textContent=labels.done;
 }catch(err){console.error(err);status.textContent=labels.error;}finally{button.disabled=false;progress.hidden=true;}
}
document.querySelector('#download-button')?.addEventListener('click',verifiedDownload);
const filters=[...document.querySelectorAll('[data-filter]')];filters.forEach(button=>button.addEventListener('click',()=>{const f=button.dataset.filter;filters.forEach(b=>b.setAttribute('aria-pressed',String(b===button)));document.querySelectorAll('.gallery figure').forEach(el=>{el.hidden=f!=='all'&&el.dataset.kind!==f;});}));
