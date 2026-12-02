"""Android entry point: copy packaged web assets and start the local API."""
import os
import base64
import threading
import time
from pathlib import Path

_server_thread = None

def _copy_assets(asset_manager, asset_dir, target_dir):
    target_dir.mkdir(parents=True, exist_ok=True)
    for name in asset_manager.list(asset_dir):
        rel = f"{asset_dir}/{name}" if asset_dir else name
        children = asset_manager.list(rel)
        if children:
            _copy_assets(asset_manager, rel, target_dir / name)
        else:
            target = target_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            stream = asset_manager.open(rel)
            try:
                with open(str(target), "wb") as out:
                    buf = bytearray(64 * 1024)
                    while True:
                        count = stream.read(buf)
                        if count <= 0:
                            break
                        out.write(buf[:count])
            finally:
                stream.close()

def start_server(files_dir, asset_manager):
    global _server_thread
    home = Path(files_dir) / "srt-video-studio"
    home.mkdir(parents=True, exist_ok=True)
    _copy_assets(asset_manager, "web", home / "web")
    # Decode the bundled original click effect into the renderer's expected path.
    try:
        source = asset_manager.open("click.wav.b64")
        try:
            encoded = bytearray()
            buffer = bytearray(8192)
            while True:
                count = source.read(buffer)
                if count <= 0:
                    break
                encoded.extend(buffer[:count])
        finally:
            source.close()
        home.joinpath("click.wav").write_bytes(base64.b64decode(encoded))
    except Exception:
        # Rendering remains available without the optional click effect.
        pass
    os.environ["SRT_STUDIO_HOME"] = str(home)
    os.environ["SRT_STUDIO_ANDROID"] = "1"

    import server
    import uvicorn

    def run():
        config = uvicorn.Config(
            server.app, host="127.0.0.1", port=8765,
            log_level="warning", access_log=False
        )
        uvicorn.Server(config).run()

    _server_thread = threading.Thread(target=run, daemon=True, name="SRTStudioAPI")
    _server_thread.start()

    for _ in range(100):
        try:
            import urllib.request
            with urllib.request.urlopen("http://127.0.0.1:8765/api/version", timeout=0.3):
                return True
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Local video engine did not start within 10 seconds")
