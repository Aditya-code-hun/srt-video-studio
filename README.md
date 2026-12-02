# SRT Video Studio — Mobile Web App

A mobile-first web interface with server-side FFmpeg rendering. Adapted from the uploaded SRT Video Generator source.

## Features
- Upload multiple JPG/JPEG/PNG/WEBP/BMP images; natural filename order (`image2` before `image10`).
- Upload SRT timestamps; each image starts at the matching cue.
- Optional music/narration, animated 100–105% zoom, and image-change click sound.
- Landscape 16:9 (1920×1080) or portrait 9:16 (1080×1920), MP4 output.
- Live progress, cancellation, in-browser preview and download.
- Server-side rendering; your phone only uploads files and previews the result.

## Deploy from a phone
1. Create a GitHub repository and upload all files in this folder.
2. In Render, choose **New → Blueprint**, connect the repository, and deploy using `render.yaml` (or create a Docker web service using the Dockerfile).
3. Use a paid persistent service for real use. Free services may sleep, run out of RAM/disk, or terminate long video renders. Set `MAX_UPLOAD_MB` based on your host limits.
4. Open the deployed HTTPS URL on Android Chrome. Use **Add to Home screen** for an app-like shortcut.

## Local run
Install Python 3.12+, FFmpeg, then:
```bash
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000`.

## Important deployment notes
- This starter keeps job metadata in process memory and generated files on local disk. A restart loses job status/files. Use one instance and one worker initially.
- Add authentication, per-user quotas, object storage, automatic file expiry, and a durable job queue before public launch.
- Do not expose an unauthenticated public instance to unknown users: video rendering consumes CPU, RAM, disk, and bandwidth.
- This is a functional starter project, not a deployed public URL. You must connect a hosting account and deploy it.
