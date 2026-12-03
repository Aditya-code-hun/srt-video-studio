# SRT Video Studio

SRT Video Studio includes an Android app (v2.1.2) and a separate mobile-web starter project.

## Android app — v2.1.2

The Android APK lets you import media, preview, render, and export videos on your Android device.

- **Free APK:** [Download the latest release](https://github.com/Aditya-code-hun/srt-video-studio/releases/latest)
- **Privacy policy:** [Android privacy policy](PRIVACY_POLICY.md)
- **Support:** [Report a bug or ask for help](https://github.com/Aditya-code-hun/srt-video-studio/issues)

For support, include your app version, Android version, device model, and the steps to reproduce the issue. Do not attach private media files, passwords, or other sensitive information.

## Mobile-web starter project

The repository also contains a separate mobile-first web interface with server-side FFmpeg rendering. This is not the same as the Android APK.

### Features
- Upload multiple JPG/JPEG/PNG/WEBP/BMP images; natural filename order (`image2` before `image10`).
- Upload SRT timestamps; each image starts at the matching cue.
- Optional music/narration, animated 100–105% zoom, and image-change click sound.
- Landscape 16:9 (1920×1080) or portrait 9:16 (1080×1920), MP4 output.
- Live progress, cancellation, in-browser preview and download.

### Deploy the web version
1. Connect this repository to Render.
2. Choose **New → Blueprint** and deploy using `render.yaml` (or create a Docker web service using the Dockerfile).
3. Use authentication, quotas, persistent/object storage, automatic file expiry, and a durable job queue before exposing a public instance. Rendering consumes CPU, RAM, disk, and bandwidth.
4. The web version uploads selected media to the hosting server for processing. Publish a separate privacy policy before public deployment.

### Run locally
Install Python 3.12+ and FFmpeg, then:
```bash
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000`.

## Support

Use [GitHub Issues](https://github.com/Aditya-code-hun/srt-video-studio/issues) for support and bug reports.
