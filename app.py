import os
import json
from flask import Flask, render_template, request, redirect, url_for, jsonify, send_from_directory

from timelapse.controller import TimelapseController
from timelapse.utils import ensure_dir, safe_int, generate_video, list_images_sorted, list_videos_sorted, delete_video


APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(APP_DIR, "data")
IMAGES_DIR = os.path.join(DATA_DIR, "images")
VIDEOS_DIR = os.path.join(DATA_DIR, "videos")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")


def load_config():
    default = {
        "interval_seconds": 10,
        "resolution": [1920, 1080],
        "image_format": "jpg",
        "output_dir": IMAGES_DIR,
        "video_dir": VIDEOS_DIR,
        "camera_backend": "auto",
        "ffmpeg_path": None,
    }
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                cfg = json.load(f)
                default.update(cfg)
        except Exception:
            pass
    return default


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


ensure_dir(DATA_DIR)
ensure_dir(IMAGES_DIR)
ensure_dir(VIDEOS_DIR)
config = load_config()

controller = TimelapseController(
    output_dir=config["output_dir"],
    interval_seconds=config["interval_seconds"],
    resolution=tuple(config["resolution"]),
    image_format=config["image_format"],
    camera_backend=config.get("camera_backend", "auto"),
)

app = Flask(__name__)


@app.route("/")
def index():
    status = controller.status()
    videos = list_videos_sorted(VIDEOS_DIR)
    latest_video = videos[-1] if videos else None
    latest_video_url = url_for("download_video", filename=latest_video) if latest_video else None
    return render_template("index.html", status=status, cfg=config, videos=videos, latest_video_url=latest_video_url)


@app.post("/start")
def start():
    interval = safe_int(request.form.get("interval"), default=config["interval_seconds"], minimum=1)
    width = safe_int(request.form.get("width"), default=config["resolution"][0], minimum=16)
    height = safe_int(request.form.get("height"), default=config["resolution"][1], minimum=16)
    backend = request.form.get("backend", config.get("camera_backend", "auto"))

    controller.update_settings(interval_seconds=interval, resolution=(width, height), camera_backend=backend)
    controller.start()

    config["interval_seconds"] = interval
    config["resolution"] = [width, height]
    config["camera_backend"] = backend
    save_config(config)

    return redirect(url_for("index"))


@app.post("/stop")
def stop():
    controller.stop()
    return redirect(url_for("index"))


@app.post("/capture")
def capture_once():
    path = controller.capture_once()
    return jsonify({"ok": True, "path": path})


@app.get("/status")
def status():
    return jsonify(controller.status())


@app.get("/latest.jpg")
def latest_jpg():
    latest = controller.latest_image_path()
    if not latest:
        return ("No image yet", 404)
    directory, filename = os.path.split(latest)
    return send_from_directory(directory, filename)


@app.get("/images")
def images_list():
    images = list_images_sorted(IMAGES_DIR)
    return jsonify(images)


@app.post("/video")
def create_video():
    fps = safe_int(request.form.get("fps"), default=24, minimum=1)
    name = request.form.get("name", "timelapse.mp4").strip() or "timelapse.mp4"
    out_path = os.path.join(VIDEOS_DIR, name)
    ensure_dir(VIDEOS_DIR)
    ok, msg, count = generate_video(images_dir=IMAGES_DIR, output_path=out_path, fps=fps)
    url = url_for("download_video", filename=name) if ok else None
    return jsonify({"ok": ok, "message": msg, "output": out_path if ok else None, "url": url, "count": count})


@app.get("/videos/<path:filename>")
def download_video(filename):
    return send_from_directory(VIDEOS_DIR, filename, as_attachment=True)


@app.post("/clear_images")
def clear_images_endpoint():
    count = controller.clear_images()
    return jsonify({"ok": True, "deleted": count})


@app.post("/videos/delete")
def delete_video_endpoint():
    name = request.form.get("name", "").strip()
    ok, msg = delete_video(VIDEOS_DIR, name)
    return jsonify({"ok": ok, "message": msg})


if __name__ == "__main__":
    # Host on all interfaces for LAN access
    app.run(host="0.0.0.0", port=5000, debug=False)
