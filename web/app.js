const $=s=>document.querySelector(s);
const form=$("#form"), images=$("#images"), srt=$("#srt"), audio=$("#audio");
let jobId=null, videoUrl=null;
const mimeExt={ "image/jpeg":".jpg", "image/png":".png", "image/webp":".webp", "image/bmp":".bmp" };
const allowed=new Set([".jpg",".jpeg",".png",".webp",".bmp"]);
function toast(msg){const t=$("#toast");t.textContent=msg;t.classList.add("show");setTimeout(()=>t.classList.remove("show"),4500)}
function extOf(name){const i=(name||"").lastIndexOf(".");return i>=0?(name.slice(i).toLowerCase()):""}
function natural(a,b){return a.name.localeCompare(b.name,undefined,{numeric:true,sensitivity:"base"})}
function countCues(text){return (text.match(/\d{2}:\d{2}:\d{2}[,.]\d{3}\s+-->\s+\d{2}:\d{2}:\d{2}[,.]\d{3}/g)||[]).length}
function normalizedImage(file,index){
 const mime=(file.type||"").toLowerCase().split(";")[0];
 const ext=allowed.has(extOf(file.name))?extOf(file.name):mimeExt[mime];
 if(!ext)return null;
 const name=extOf(file.name)===ext?file.name:`image_${String(index+1).padStart(3,"0")}${ext}`;
 return new File([file],name,{type:mime||({".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp",".bmp":"image/bmp"}[ext]),lastModified:file.lastModified});
}
images.addEventListener("change",()=>{
 const selected=[...images.files];
 const valid=selected.map(normalizedImage).filter(Boolean);
 $("#imageInfo").textContent=valid.length?`${valid.length} supported image(s) selected`:"No supported images selected";
 if(selected.length!==valid.length)toast("Only JPG, PNG, WEBP and BMP images are supported.");
});
srt.addEventListener("change",()=>{$("#srtInfo").textContent=srt.files[0]?.name||"No SRT selected"});
audio.addEventListener("change",()=>{$("#audioInfo").textContent=audio.files[0]?.name||"No audio selected"});
document.querySelectorAll(".ratio").forEach(el=>el.addEventListener("click",()=>{document.querySelectorAll(".ratio").forEach(x=>x.classList.remove("active"));el.classList.add("active")}));
async function request(url,opts){const r=await fetch(url,opts);let body={};try{body=await r.json()}catch{}if(!r.ok)throw Error(body.detail||"Server request failed");return body}
form.addEventListener("submit",async e=>{
 e.preventDefault();
 const imgs=[...images.files].map(normalizedImage).filter(Boolean).sort(natural);
 if(!imgs.length)return toast("Choose JPG, PNG, WEBP or BMP images.");
 const selectedSrt=srt.files[0];
 if(!selectedSrt)return toast("Choose an SRT file.");
 const srtText=await selectedSrt.text();
 const cues=countCues(srtText);
 if(!cues)return toast("Selected file is not a valid SRT subtitle file.");
 if(extOf(selectedSrt.name)!==".srt" && selectedSrt.type && !["text/plain","application/x-subrip","application/octet-stream"].includes(selectedSrt.type.toLowerCase()))return toast("Please select an SRT file only.");
 if(imgs.length<cues)return toast(`You have ${imgs.length} images but ${cues} SRT cues. Add at least ${cues} images.`);
 const srtUpload=extOf(selectedSrt.name)===".srt"?selectedSrt:new File([selectedSrt],"captions.srt",{type:"application/x-subrip",lastModified:selectedSrt.lastModified});
 const data=new FormData();data.append("srt_file",srtUpload,"captions.srt");imgs.forEach(f=>data.append("images",f,f.name));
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
