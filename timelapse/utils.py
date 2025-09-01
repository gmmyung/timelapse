import os
import time
import glob
import shutil
import subprocess
from typing import List, Tuple


def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


def safe_int(value, default: int, minimum: int = None, maximum: int = None) -> int:
    try:
        v = int(value)
    except Exception:
        v = default
    if minimum is not None:
        v = max(minimum, v)
    if maximum is not None:
        v = min(maximum, v)
    return v


def safe_resolution(width, height, default=(1920, 1080)) -> Tuple[int, int]:
    try:
        w = int(width)
        h = int(height)
        if w > 0 and h > 0:
            return (w, h)
    except Exception:
        pass
    return default


def timestamp_filename() -> str:
    t = time.localtime()
    ms = int((time.time() - int(time.time())) * 1000)
    return time.strftime("%Y%m%d_%H%M%S", t) + f"_{ms:03d}"


def list_images_sorted(images_dir: str) -> List[str]:
    patterns = ["*.jpg", "*.jpeg", "*.png"]
    files = []
    for p in patterns:
        files.extend(glob.glob(os.path.join(images_dir, p)))
    files.sort()
    return [os.path.relpath(f, images_dir) for f in files]


def generate_video(images_dir: str, output_path: str, fps: int = 24) -> tuple[bool, str, int]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False, "ffmpeg not found. Install it to enable video generation.", 0
    # Count images first (jpg only for now to match input pattern)
    images = sorted(glob.glob(os.path.join(images_dir, "*.jpg")))
    if len(images) == 0:
        return False, "No images found to build video.", 0
    # Use glob pattern to include JPG images in lexicographic order
    cmd = [
        ffmpeg,
        "-y",
        "-framerate",
        str(fps),
        "-pattern_type",
        "glob",
        "-i",
        "*.jpg",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        output_path,
    ]
    try:
        subprocess.run(cmd, cwd=images_dir, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return True, "Video created successfully.", len(images)
    except subprocess.CalledProcessError as e:
        return False, f"ffmpeg error: {e.stderr.decode(errors='ignore')[:400]}", len(images)


def list_videos_sorted(videos_dir: str) -> List[str]:
    patterns = ["*.mp4", "*.mov", "*.mkv"]
    files = []
    for p in patterns:
        files.extend(glob.glob(os.path.join(videos_dir, p)))
    files.sort()
    return [os.path.relpath(f, videos_dir) for f in files]


def clear_images(images_dir: str) -> int:
    patterns = ["*.jpg", "*.jpeg", "*.png"]
    removed = 0
    for p in patterns:
        for f in glob.glob(os.path.join(images_dir, p)):
            try:
                os.remove(f)
                removed += 1
            except FileNotFoundError:
                pass
            except Exception:
                # Ignore partial failures; return best-effort count
                pass
    return removed


def _is_safe_filename(name: str) -> bool:
    # No path separators; base name must match
    return name and (name == os.path.basename(name)) and (".." not in name)


def delete_video(videos_dir: str, filename: str) -> tuple[bool, str]:
    if not _is_safe_filename(filename):
        return False, "invalid filename"
    path = os.path.join(videos_dir, filename)
    try:
        os.remove(path)
        return True, "deleted"
    except FileNotFoundError:
        return False, "not found"
    except Exception as e:
        return False, f"error: {e}"
