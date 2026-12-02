#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"

echo "Checking Termux dependencies..."
command -v python >/dev/null 2>&1 || {
  echo "Python not found. Run: pkg install python"
  exit 1
}
command -v ffmpeg >/dev/null 2>&1 || {
  echo "FFmpeg not found. Run: pkg install ffmpeg"
  exit 1
}

echo "Installing or checking Python dependencies..."
python -m pip install -r requirements.txt

echo
echo "Starting SRT Video Studio..."
echo "Open Chrome and visit: http://127.0.0.1:8000"
echo "Keep Termux open while rendering. Press CTRL+C to stop."
python -m uvicorn server:app --host 127.0.0.1 --port 8000
