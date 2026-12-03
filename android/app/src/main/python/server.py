import os, re, shutil, tempfile, threading
from pathlib import Path
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from app_config import APP_NAME, APP_DESCRIPTION, APP_VERSION
from srt_parser import parse_srt
from video_generator import create_video, GenerationCanceled, SUPPORTED_IMAGE_EXTENSIONS

ROOT = Path(__file__).resolve().parent
APP_HOME = Path(os.getenv("SRT_STUDIO_HOME", str(ROOT)))
WEB = APP_HOME / "web" if os.getenv("SRT_STUDIO_ANDROID") else ROOT / "web"
SFX = APP_HOME / "click.wav" if os.getenv("SRT_STUDIO_ANDROID") else ROOT / "sfx" / "click.wav"
OUTPUT = APP_HOME / "output"; OUTPUT.mkdir(exist_ok=True)
FFMPEG = os.getenv("FFMPEG_PATH", "__ffmpegkit__" if os.getenv("SRT_STUDIO_ANDROID") else "ffmpeg")
MAX_TOTAL_MB = int(os.getenv("MAX_UPLOAD_MB", "450"))
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
app = FastAPI(title=APP_NAME)
jobs, events, lock = {}, {}, threading.Lock()
executor = ThreadPoolExecutor(max_workers=int(os.getenv("WORKERS", "1")))

def natural_key(name):
    return [int(x) if x.isdigit() else x.casefold() for x in re.split(r"(\d+)", name)]

def update(jid, **kw):
    with lock: jobs[jid].update(kw)

def worker(jid, imgs, cues, work, out, cancel, audio, zoom, sfx, ratio):
    total = len(cues)
    def started(i, name):
        update(jid, current_image=i+1, current_filename=name,
               progress=min(88, round((i/max(total,1))*88)), phase=f"Rendering image {i+1} of {total}")
    def stage(msg, pct): update(jid, phase=msg, progress=pct)
    try:
        create_video(imgs, cues, FFMPEG, work, out, started, cancel, audio, zoom,
                     SFX if sfx else None, ratio, stage)
        update(jid, state="complete", progress=100, phase="Complete", current_filename="", output_name=out.name)
    except GenerationCanceled:
        update(jid, state="canceled", phase="Canceled", error="Generation canceled.")
    except Exception as e:
        update(jid, state="error", phase="Failed", error=str(e)[-1800:])
    finally:
        shutil.rmtree(work, ignore_errors=True)
        with lock: events.pop(jid, None)

@app.get("/api/version")
def version():
    return {"name": APP_NAME, "description": APP_DESCRIPTION, "version": APP_VERSION}

@app.post("/api/generate")
async def generate(srt_file: UploadFile=File(...), images: list[UploadFile]=File(...),
                   audio_file: UploadFile|None=File(None), apply_zoom: bool=Form(True),
                   apply_sfx: bool=Form(True), aspect_ratio: str=Form("16:9")):
    if not srt_file.filename or not srt_file.filename.lower().endswith(".srt"):
        raise HTTPException(400, "Please upload an .srt file.")
    if aspect_ratio not in {"16:9","9:16"}: raise HTTPException(400, "Invalid aspect ratio.")
    valid = [f for f in images if Path(f.filename or "").suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS]
    valid.sort(key=lambda f: natural_key(f.filename or ""))
    if not valid: raise HTTPException(400, "Upload JPG, JPEG, PNG, WEBP, or BMP images.")
    work = Path(tempfile.mkdtemp(prefix="srtstudio_"))
    try:
        srt_data = await srt_file.read()
        if len(srt_data) > MAX_TOTAL_MB * 1024 * 1024:
            raise HTTPException(413, f"Uploads exceed {MAX_TOTAL_MB} MB.")
        srt_path = work/"captions.srt"
        srt_path.write_bytes(srt_data)
        try:
            cues = parse_srt(srt_path)
        except (ValueError, UnicodeDecodeError) as exc:
            raise HTTPException(400, f"Invalid SRT file: {exc}") from exc
        if len(valid) < len(cues):
            raise HTTPException(400, f"SRT has {len(cues)} cues but only {len(valid)} supported images were uploaded.")
        img_paths=[]; total= srt_path.stat().st_size
        for i, f in enumerate(valid):
            ext=Path(f.filename).suffix.lower()
            dest=work/f"image_{i:05d}{ext}"
            data=await f.read(); total += len(data)
            if total > MAX_TOTAL_MB*1024*1024: raise HTTPException(413, f"Uploads exceed {MAX_TOTAL_MB} MB.")
            dest.write_bytes(data); img_paths.append(dest)
        audio_path=None
        if audio_file and audio_file.filename:
            ext=Path(audio_file.filename).suffix.lower()
            if ext not in AUDIO_EXT: raise HTTPException(400, "Unsupported audio format.")
            audio_path=work/f"audio{ext}"; data=await audio_file.read(); total+=len(data)
            if total > MAX_TOTAL_MB*1024*1024: raise HTTPException(413, f"Uploads exceed {MAX_TOTAL_MB} MB.")
            audio_path.write_bytes(data)
        jid=uuid4().hex
        safe=re.sub(r"[^A-Za-z0-9._-]+","_",Path(srt_file.filename).stem)[:70] or "slideshow"
        out=OUTPUT/f"{jid}_{safe}.mp4"
        with lock:
            jobs[jid]={"state":"working","progress":0,"current_image":0,"total_images":len(cues),
                       "current_filename":"","phase":"Queued","error":""}
            events[jid]=threading.Event()
        # The click.wav asset is unpacked by android_bootstrap.py on Android.
        # Enable SFX on Android as well; FFmpegKit full includes the required
        # asplit, adelay and amix audio filters.
        if apply_sfx and not SFX.is_file():
            raise HTTPException(500, "Click sound asset is missing. Reinstall the app.")
        effective_sfx = apply_sfx and SFX.is_file()
        executor.submit(worker,jid,img_paths,cues,work,out,events[jid],audio_path,apply_zoom,effective_sfx,aspect_ratio)
        return {"job_id":jid}
    except Exception:
        shutil.rmtree(work, ignore_errors=True)
        raise

@app.get("/api/jobs/{jid}")
def status(jid):
    with lock:
        if jid not in jobs: raise HTTPException(404,"Job not found.")
        return dict(jobs[jid])

@app.post("/api/jobs/{jid}/cancel")
def cancel(jid):
    with lock:
        if jid not in jobs: raise HTTPException(404,"Job not found.")
        if jobs[jid]["state"]=="working" and jid in events:
            jobs[jid]["state"]="canceling"; events[jid].set()
        return dict(jobs[jid])

def completed_video_path(jid):
    with lock:
        job=jobs.get(jid)
        if not job: raise HTTPException(404,"Job not found.")
        if job["state"]!="complete": raise HTTPException(409,"Video is not ready.")
        name=job["output_name"]
    path=OUTPUT/name
    if not path.is_file(): raise HTTPException(404,"Video file expired or unavailable.")
    return path, name

def _stream_file_range(path, start, length, chunk_size=1024 * 1024):
    with path.open("rb") as source:
        source.seek(start)
        remaining = length
        while remaining > 0:
            chunk = source.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk

@app.get("/api/jobs/{jid}/preview")
def preview(jid, request: Request):
    path, name = completed_video_path(jid)
    size = path.stat().st_size
    range_header = request.headers.get("range")
    common = {
        "Accept-Ranges": "bytes",
        "Content-Type": "video/mp4",
        "Content-Disposition": f'inline; filename="{name}"',
        "Cache-Control": "no-store",
    }
    if not range_header:
        return FileResponse(path, media_type="video/mp4", filename=name,
                            content_disposition_type="inline",
                            headers={"Accept-Ranges": "bytes", "Cache-Control": "no-store"})
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
    if not match or size <= 0:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}", "Accept-Ranges": "bytes"})
    first, last = match.groups()
    if first:
        start = int(first)
        end = min(int(last), size - 1) if last else size - 1
    else:
        suffix = int(last or 0)
        if suffix <= 0:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}", "Accept-Ranges": "bytes"})
        start, end = max(0, size - suffix), size - 1
    if start >= size or end < start:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}", "Accept-Ranges": "bytes"})
    length = end - start + 1
    headers = {
        **common,
        "Content-Range": f"bytes {start}-{end}/{size}",
        "Content-Length": str(length),
    }
    return StreamingResponse(_stream_file_range(path, start, length),
                             status_code=206, headers=headers, media_type="video/mp4")

@app.get("/api/jobs/{jid}/download")
def download(jid):
    path, name = completed_video_path(jid)
    return FileResponse(path, media_type="video/mp4", filename=name)

app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
