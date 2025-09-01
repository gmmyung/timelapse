Timelapse Camera (Raspberry Pi)

Simple Python app to capture timelapse images with a Raspberry Pi camera and control it via a web UI. It prefers Picamera2 when available and falls back to the `libcamera-still` CLI. Video generation uses `ffmpeg` if installed.

Features
- Start/stop timelapse with interval and resolution
- One-off capture
- Live status and latest image preview
- List and download images (API)
- Generate MP4 timelapse from captured images (requires ffmpeg)

Quick Start
1. Ensure the camera works (Raspberry Pi OS Bookworm uses libcamera). Enable camera in `raspi-config` if needed and reboot.
2. Optional but recommended: `sudo apt install -y ffmpeg`
3. (If using Picamera2) ensure `sudo apt install -y python3-picamera2` or use the official image with it preinstalled.
4. Install Flask if not present: `pip3 install flask` (or `sudo apt install python3-flask`).
5. Run the app:

   python3 app.py

6. Open the web UI at: `http://<pi-hostname-or-ip>:5000/`

Directory Layout
- `app.py` — Flask app entrypoint
- `timelapse/` — library modules (camera, controller, utils)
- `templates/` — HTML templates
- `data/images/` — captured images (created at runtime)
- `data/videos/` — generated videos (created at runtime)

Notes
- If Picamera2 is unavailable, the app will try `libcamera-still`. Make sure it is in PATH.
- Video generation requires `ffmpeg`. Without it, the UI action will report an error.
- This is a simple reference app designed to be easy to read and extend.

