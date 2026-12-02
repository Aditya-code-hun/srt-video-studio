const $=s=>document.querySelector(s);
const form=$("#form"), images=$("#images"), srt=$("#srt"), audio=$("#audio");
let jobId=null, poller=null, videoUrl=null;
const allowed=new Set([".jpg",".jpeg",".png",".webp",".bmp"]);
function toast(msg){const t=$("#toast");t.textContent=msg;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),4500)}
function natural(a,b){return a.name.localeCompare(b.name,undefined,{numeric:true,sensitivity:"base"})}
function countCues(text){return (text.match(/\d{2}:\d{2}:\d{2}[,.]\d{3}\s+-->\s+\d{2}:\d{2}:\d{2}[,.]\d{3}/g)||[]).length}
// Explicitly forward upload-tile taps to the hidden file inputs (Android WebView).
document.querySelectorAll("label.upload").forEach(label=>{
 label.addEventListener("click",event=>{
  event.preventDefault();
  const input=document.getElementById(label.htmlFor);
  if(input) input.click();
 });
});
images.addEventListener("change",()=>{$("#imageInfo").textContent=`${images.files.length} file(s) selected`});
srt.addEventListener("change",()=>{$("#srtInfo").textContent=srt.files[0]?.name||"No SRT selected"});
audio.addEventListener("change",()=>{$("#audioInfo").textContent=audio.files[0]?.name||"No audio selected"});
document.querySelectorAll(".ratio").forEach(el=>el.addEventListener("click",()=>{document.querySelectorAll(".ratio").forEach(x=>x.classList.remove("active"));el.classList.add("active")}));
async function request(url,opts){const r=await fetch(url,opts);let body={};try{body=await r.json()}catch{}if(!r.ok)throw Error(body.detail||"Server request failed");return body}
form.addEventListener("submit",async e=>{
 e.preventDefault(); const imgs=[...images.files].filter(f=>allowed.has(f.name.slice(f.name.lastIndexOf(".")).toLowerCase())).sort(natural);
 if(!imgs.length)return toast("Choose at least one supported image.");
 if(!srt.files[0])return toast("Choose an SRT file.");
 const cues=countCues(await srt.files[0].text());
 if(!cues)return toast("No valid SRT timestamps detected.");
 if(imgs.length<cues)return toast(`You have ${imgs.length} images but ${cues} SRT cues. Add at least ${cues} images.`);
 const data=new FormData();data.append("srt_file",srt.files[0]);imgs.forEach(f=>data.append("images",f,f.name));
 if(audio.files[0])data.append("audio_file",audio.files[0],audio.files[0].name);
 data.append("apply_zoom",$("#zoom").checked);data.append("apply_sfx",$("#sfx").checked);
 data.append("aspect_ratio",document.querySelector('input[name="ratio"]:checked').value);
 const btn=$("#generate");btn.disabled=true;btn.innerHTML="<span>◌</span> Uploading assets…";
 $("#progressPanel").hidden=false;$("#result").hidden=true;$("#bar").style.width="0%";$("#percent").textContent="0%";
 try{
  const start=await request("/api/generate",{method:"POST",body:data});jobId=start.job_id;
  $("#phase").textContent="Queued for rendering";$("#detail").textContent="Server is preparing your files…";
  $("#cancel").disabled=false;
  while(jobId){
   await new Promise(r=>setTimeout(r,1000));
   const j=await request(`/api/jobs/${jobId}`);
   $("#bar").style.width=j.progress+"%";$("#percent").textContent=j.progress+"%";
   $("#phase").textContent=j.phase||"Rendering";$("#detail").textContent=j.current_filename?`Image ${j.current_image} of ${j.total_images} · ${j.current_filename}`:(j.error||"Working on your video…");
   if(j.state==="error")throw Error(j.error||"Rendering failed.");
   if(j.state==="canceled"||j.state==="canceling")throw Error("Rendering canceled.");
   if(j.state==="complete"){
    $("#phase").textContent="Your video is ready";$("#detail").textContent="Rendering complete. Preview or download your MP4.";
    const response=await fetch(`/api/jobs/${jobId}/download`);if(!response.ok)throw Error("Video created, but download failed.");
    const blob=await response.blob();if(videoUrl)URL.revokeObjectURL(videoUrl);videoUrl=URL.createObjectURL(blob);
    $("#preview").src=videoUrl;$("#download").href=videoUrl;$("#download").download=j.output_name||"slideshow.mp4";
    $("#resultText").textContent=j.output_name||"MP4 ready";$("#result").hidden=false;$("#result").scrollIntoView({behavior:"smooth"});
    jobId=null;break;
   }
  }
 }catch(err){toast(err.message);$("#phase").textContent="Something needs attention";$("#detail").textContent=err.message}
 finally{btn.disabled=false;btn.innerHTML="<span>✦</span> Generate video <span>→</span>";}
});
$("#cancel").addEventListener("click",async()=>{if(!jobId)return;$("#cancel").disabled=true;try{await fetch(`/api/jobs/${jobId}/cancel`,{method:"POST"});toast("Cancellation requested.")}catch{toast("Could not contact server.")}});
if("serviceWorker" in navigator) window.addEventListener("load",()=>navigator.serviceWorker.register("/sw.js").catch(()=>{}));
