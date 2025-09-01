import os
import threading
import time
from typing import Dict, Optional, Tuple

from .camera import create_camera, BaseCamera
from .utils import ensure_dir, timestamp_filename, clear_images


class TimelapseController:
    def __init__(
        self,
        output_dir: str,
        interval_seconds: int = 10,
        resolution: Tuple[int, int] = (1920, 1080),
        image_format: str = "jpg",
        camera_backend: str = "auto",
    ):
        self.output_dir = output_dir
        self.interval_seconds = interval_seconds
        self.resolution = resolution
        self.image_format = image_format
        self.camera_backend = camera_backend

        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._capture_lock = threading.Lock()
        self._camera: Optional[BaseCamera] = None
        self._last_image_path: Optional[str] = None
        self._images_captured = 0

        ensure_dir(self.output_dir)

    # Lifecycle
    def start(self):
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop.clear()
            # (Re)create camera for current backend and resolution
            try:
                self._camera = create_camera(self.resolution, self.camera_backend)
                try:
                    self._camera.start()
                except Exception:
                    # Some backends do not require explicit start
                    pass
            except Exception:
                # If preferred backend fails, attempt fallback to libcamera-still
                self.camera_backend = "libcamera-still"
                self._camera = create_camera(self.resolution, self.camera_backend)
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()

    def stop(self):
        with self._lock:
            self._stop.set()
            t = self._thread
        if t and t.is_alive():
            t.join(timeout=max(2, self.interval_seconds + 2))
        with self._lock:
            self._thread = None
            if self._camera:
                try:
                    self._camera.stop()
                except Exception:
                    pass
                self._camera = None

    def update_settings(
        self,
        interval_seconds: Optional[int] = None,
        resolution: Optional[Tuple[int, int]] = None,
        camera_backend: Optional[str] = None,
    ):
        with self._lock:
            if interval_seconds is not None:
                self.interval_seconds = int(max(1, interval_seconds))
            if resolution is not None:
                self.resolution = (int(resolution[0]), int(resolution[1]))
            if camera_backend is not None:
                self.camera_backend = camera_backend
            # Camera will be (re)created next start, or we could restart here.

    # Operations
    def capture_once(self) -> Optional[str]:
        ensure_dir(self.output_dir)
        path = os.path.join(self.output_dir, f"{timestamp_filename()}.{self.image_format}")
        with self._capture_lock:
            # Prefer the shared camera if running, otherwise create a temporary one
            with self._lock:
                cam = self._camera
            temp_cam = False
            if cam is None:
                cam = create_camera(self.resolution, self.camera_backend)
                temp_cam = True
            temp_started = False
            try:
                try:
                    cam.start()
                    temp_started = True
                except Exception:
                    pass
                cam.capture(path)
                with self._lock:
                    self._last_image_path = path
                    self._images_captured += 1
                return path
            finally:
                if temp_cam:
                    # Only stop/close if we created a temporary camera
                    if temp_started:
                        try:
                            cam.stop()
                        except Exception:
                            pass

    def latest_image_path(self) -> Optional[str]:
        with self._lock:
            return self._last_image_path

    def status(self) -> Dict:
        with self._lock:
            running = bool(self._thread and self._thread.is_alive())
            return {
                "running": running,
                "interval_seconds": self.interval_seconds,
                "resolution": list(self.resolution),
                "image_format": self.image_format,
                "backend": self.camera_backend,
                "images_captured": self._images_captured,
                "last_image": self._last_image_path,
            }

    # Background loop
    def _run_loop(self):
        next_time = time.time()
        while not self._stop.is_set():
            now = time.time()
            if now < next_time:
                time.sleep(min(0.2, next_time - now))
                continue

            try:
                path = self.capture_once()
                with self._lock:
                    self._last_image_path = path
            except Exception:
                # Best-effort capture; continue loop
                pass

            next_time = time.time() + self.interval_seconds

    def clear_images(self) -> int:
        # Prevent capture while cleaning up
        with self._capture_lock:
            count = clear_images(self.output_dir)
            with self._lock:
                self._images_captured = 0
                self._last_image_path = None
            return count
