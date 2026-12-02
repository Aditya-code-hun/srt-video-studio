"""Android entry point. Starts the local FastAPI server inside the app process."""
import os
import threading
import time
from pathlib import Path

_server_thread = None

def start_server(files_dir):
    global _server_thread
    home = Path(files_dir) / "srt-video-studio"
    home.mkdir(parents=True, exist_ok=True)
    os.environ["SRT_STUDIO_HOME"] = str(home)
    # Assets are copied from the APK on first run before importing server.
    from java import jclass
    AssetManager = jclass("android.content.Context").getAssets
    # The actual asset extraction and FFmpeg adapter are completed in the next integration step.
    import server
    import uvicorn
    def run():
        config = uvicorn.Config(server.app, host="127.0.0.1", port=8765, log_level="warning")
        uvicorn.Server(config).run()
    _server_thread = threading.Thread(target=run, daemon=True)
    _server_thread.start()
    for _ in range(100):
        try:
            import urllib.request
            urllib.request.urlopen("http://127.0.0.1:8765/api/version", timeout=0.2)
            return True
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Local video engine did not start")
