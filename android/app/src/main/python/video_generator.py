import subprocess, threading, os, shlex
from pathlib import Path
from srt_parser import Cue

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
FPS = 30
RATIOS = {"16:9": (1920, 1080), "9:16": (1080, 1920)}
_ANDROID_H264_ENCODER = None

def android_h264_encoder():
    """Choose only an encoder actually compiled into this FFmpegKit AAR."""
    global _ANDROID_H264_ENCODER
    if _ANDROID_H264_ENCODER is not None:
        return _ANDROID_H264_ENCODER
    try:
        from java import jclass
        FFmpegKit = jclass("com.arthenica.ffmpegkit.FFmpegKit")
        session = FFmpegKit.execute("-hide_banner -encoders")
        output = session.getOutput() or ""
        if session.getReturnCode().isValueSuccess() and "h264_mediacodec" in output:
            # Prefer Android's native hardware H.264 encoder: MP4/H.264 is
            # broadly supported by Android WebView and native players.
            _ANDROID_H264_ENCODER = "h264_mediacodec"
        elif session.getReturnCode().isValueSuccess() and "libopenh264" in output:
            # OpenH264 is a software H.264 encoder and is also WebView-friendly.
            _ANDROID_H264_ENCODER = "libopenh264"
        else:
            # Last-resort fallback. MPEG-4 Part 2 may play in Gallery but is
            # not consistently decoded by Android WebView.
            _ANDROID_H264_ENCODER = "mpeg4"
    except Exception:
        _ANDROID_H264_ENCODER = "mpeg4"
    return _ANDROID_H264_ENCODER

def final_video_codec_args():
    if os.getenv("SRT_STUDIO_ANDROID"):
        encoder = android_h264_encoder()
        args = ["-c:v", encoder, "-b:v", "4M", "-pix_fmt", "yuv420p"]
        if encoder == "libopenh264":
            args += ["-profile:v", "baseline", "-tag:v", "avc1"]
        return args
    return ["-c:v", "libx264", "-b:v", "4M", "-profile:v", "baseline",
            "-level:v", "4.1", "-pix_fmt", "yuv420p", "-tag:v", "avc1"]

class GenerationCanceled(Exception):
    pass

def duration(cues, i):
    if i + 1 < len(cues):
        ms = cues[i+1].start_ms - cues[i].start_ms
    else:
        ms = max(cues[i].end_ms - cues[i].start_ms, 1000)
    return max(ms / 1000, 0.1)

def run_ffmpeg(cmd, cancel_event=None):
    if os.getenv("SRT_STUDIO_ANDROID"):
        from java import jclass
        FFmpegKit = jclass("com.arthenica.ffmpegkit.FFmpegKit")
        if cancel_event and cancel_event.is_set():
            raise GenerationCanceled()

        # Run the synchronous JNI call on a worker thread so the Python job
        # can observe cancellation and ask FFmpegKit to stop its active session.
        result = {}
        finished = threading.Event()

        def execute_android():
            try:
                result["session"] = FFmpegKit.execute(shlex.join([str(x) for x in cmd[1:]]))
            except Exception as exc:
                result["error"] = exc
            finally:
                finished.set()

        thread = threading.Thread(target=execute_android, daemon=True, name="FFmpegKitSession")
        thread.start()
        while not finished.wait(0.2):
            if cancel_event and cancel_event.is_set():
                FFmpegKit.cancel()
                finished.wait(10)
                raise GenerationCanceled()

        if cancel_event and cancel_event.is_set():
            raise GenerationCanceled()
        if "error" in result:
            raise RuntimeError("FFmpegKit execution failed: " + str(result["error"]))
        session = result.get("session")
        if session is None or not session.getReturnCode().isValueSuccess():
            detail = session.getFailStackTrace() if session is not None else None
            output = session.getOutput() if session is not None else None
            return_code = session.getReturnCode() if session is not None else None
            raw = "\n".join(x for x in (str(detail) if detail else "", str(output) if output else "") if x)
            # FFmpegKit's configuration banner can be very long and hide the
            # actual error in the Android UI. Keep the actionable tail only.
            lines = [line.strip() for line in raw.splitlines()
                     if line.strip() and "configuration:" not in line.lower()
                     and "built with" not in line.lower()]
            diagnostic = "\n".join(lines[-24:])
            raise RuntimeError("FFmpeg rendering failed. Return code: " + str(return_code) + ". " + (diagnostic[-1600:] if diagnostic else "No FFmpeg session diagnostics were returned."))
        return
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    while p.poll() is None:
        if cancel_event and cancel_event.is_set():
            p.terminate()
            try: p.wait(timeout=5)
            except subprocess.TimeoutExpired: p.kill()
            raise GenerationCanceled()
        try: p.wait(timeout=.25)
        except subprocess.TimeoutExpired: pass
    if p.returncode:
        err = (p.stderr.read() or b"").decode("utf-8", "ignore")[-1200:]
        raise RuntimeError("FFmpeg rendering failed. " + err)

def create_video(images, cues, ffmpeg, work_dir, output, on_image_started=None,
                 cancel_event=None, audio_path=None, apply_zoom=True, sfx_path=None,
                 aspect_ratio="16:9", on_stage_changed=None):
    if len(images) < len(cues):
        raise ValueError(f"The SRT has {len(cues)} cues but only {len(images)} images were uploaded.")
    if aspect_ratio not in RATIOS: raise ValueError("Choose 16:9 or 9:16.")
    w, h = RATIOS[aspect_ratio]
    segments = work_dir / "segments"; segments.mkdir(exist_ok=True)
    segment_paths = []
    for i, cue in enumerate(cues):
        if on_image_started: on_image_started(i, images[i].name)
        d = duration(cues, i); frames = max(round(d*FPS), 3)
        segment = segments / f"seg_{i:05d}.mp4"
        if apply_zoom:
            zoom_frames = max(min(frames, FPS), 3); span = max(zoom_frames-1, 1)
            zframe = f"min(on\\,{span})"
            ease = f"(1-cos(PI*{zframe}/{span}))/2"
            z = f"1+0.05*{ease}" if i % 2 == 0 else f"1.05-0.05*{ease}"
            vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
                  f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                  f"d={frames}:s={w}x{h}:fps={FPS},format=yuv420p")
            cmd = [ffmpeg, "-y", "-threads", "1", "-filter_threads", "1", "-i", str(images[i]), "-vf", vf, "-frames:v", str(frames), "-an", str(segment)]
        else:
            vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},format=yuv420p"
            cmd = [ffmpeg, "-y", "-threads", "1", "-filter_threads", "1", "-loop", "1", "-i", str(images[i]), "-vf", vf, "-t", f"{d:.3f}", "-an", str(segment)]
        run_ffmpeg(cmd, cancel_event); segment_paths.append(segment)

    concat = work_dir / "concat.txt"
    concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in segment_paths), encoding="utf-8")
    silent = work_dir / "silent.mp4"
    if on_stage_changed: on_stage_changed("Combining video segments...", 90)
    run_ffmpeg([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
                "-c", "copy", "-movflags", "+faststart", str(silent)], cancel_event)

    sfx_track = None
    if sfx_path:
        if on_stage_changed: on_stage_changed("Preparing image-change sounds...", 93)
        sfx_track = work_dir / "click_track.wav"
        delays = []; elapsed = 0
        for i in range(len(cues)):
            delays.append(elapsed); elapsed += round(duration(cues, i) * 1000)
        split = "".join(f"[c{i}]" for i in range(len(delays)))
        parts = [f"[0:a]asplit={len(delays)}{split}"]
        labels = []
        for i, ms in enumerate(delays):
            label = f"[d{i}]"; labels.append(label)
            parts.append(f"[c{i}]adelay={ms}|{ms}{label}")
        parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,aformat=sample_rates=48000:channel_layouts=stereo[aout]")
        run_ffmpeg([ffmpeg, "-y", "-i", str(sfx_path), "-filter_complex", ";".join(parts),
                    "-map", "[aout]", "-t", f"{sum(duration(cues,i) for i in range(len(cues))):.3f}",
                    "-ar", "48000", str(sfx_track)], cancel_event)

    if audio_path or sfx_track:
        if on_stage_changed: on_stage_changed("Adding audio...", 96)
        cmd = [ffmpeg, "-y", "-i", str(silent)]
        input_index = 1
        if audio_path:
            cmd += ["-stream_loop", "-1", "-i", str(audio_path)]
            music_index = input_index; input_index += 1
        if sfx_track:
            cmd += ["-i", str(sfx_track)]
            click_index = input_index
        if audio_path and sfx_track:
            graph = (f"[{music_index}:a]aresample=48000[m];"
                     f"[{click_index}:a]aresample=48000[c];"
                     "[m][c]amix=inputs=2:duration=first:dropout_transition=0[aout]")
            cmd += ["-filter_complex", graph, "-map", "0:v:0", "-map", "[aout]"]
        elif audio_path:
            cmd += ["-map", "0:v:0", "-map", f"{music_index}:a:0"]
        else:
            cmd += ["-map", "0:v:0", "-map", f"{click_index}:a:0"]
        # The LGPL FFmpegKit full AAR excludes GPL-only libx264.
        # Probe the actual encoder list and use OpenH264 when present.
        cmd += final_video_codec_args() + ["-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", str(output)]
        try:
            run_ffmpeg(cmd, cancel_event)
        except RuntimeError:
            if os.getenv("SRT_STUDIO_ANDROID") and android_h264_encoder() in {"h264_mediacodec", "libopenh264"}:
                cmd[cmd.index("-c:v") + 1] = "mpeg4"
                for flag in ("-profile:v", "-tag:v"):
                    if flag in cmd:
                        pos = cmd.index(flag); del cmd[pos:pos + 2]
                run_ffmpeg(cmd, cancel_event)
            else:
                raise
    else:
        if on_stage_changed: on_stage_changed("Finalizing compatible MP4...", 96)
        cmd = [ffmpeg, "-y", "-i", str(silent), "-map", "0:v:0"]
        cmd += final_video_codec_args() + ["-an", "-movflags", "+faststart", str(output)]
        try:
            run_ffmpeg(cmd, cancel_event)
        except RuntimeError:
            if os.getenv("SRT_STUDIO_ANDROID") and android_h264_encoder() in {"h264_mediacodec", "libopenh264"}:
                cmd[cmd.index("-c:v") + 1] = "mpeg4"
                for flag in ("-profile:v", "-tag:v"):
                    if flag in cmd:
                        pos = cmd.index(flag); del cmd[pos:pos + 2]
                run_ffmpeg(cmd, cancel_event)
            else:
                raise

def shutil_copy(src, dst):
    import shutil
    shutil.copy2(src, dst)
