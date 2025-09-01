import os
import threading
import subprocess
import time
from typing import Optional, Tuple


class BaseCamera:
    def start(self):
        pass

    def stop(self):
        pass

    def capture(self, path: str):
        raise NotImplementedError


class Picamera2Camera(BaseCamera):
    def __init__(self, resolution: Tuple[int, int]):
        from picamera2 import Picamera2

        self._picam = Picamera2()
        self._resolution = resolution
        self._lock = threading.Lock()
        self._started = False

    def start(self):
        if self._started:
            return
        from picamera2 import Picamera2

        cfg = self._picam.create_still_configuration(main={"size": self._resolution})
        self._picam.configure(cfg)
        self._picam.start()
        time.sleep(0.2)
        self._started = True

    def stop(self):
        # Ensure camera is fully released so other users can acquire it
        try:
            if self._started:
                try:
                    self._picam.stop()
                except Exception:
                    pass
            try:
                # Close releases libcamera resources
                self._picam.close()
            except Exception:
                pass
        finally:
            self._started = False

    def capture(self, path: str):
        with self._lock:
            self._picam.capture_file(path)


class LibcameraStillCamera(BaseCamera):
    def __init__(self, resolution: Tuple[int, int]):
        self._resolution = resolution

    def capture(self, path: str):
        width, height = self._resolution
        os.makedirs(os.path.dirname(path), exist_ok=True)
        cmd = [
            "libcamera-still",
            "-o",
            path,
            "--immediate",
            "--width",
            str(width),
            "--height",
            str(height),
            "--nopreview",
            "-n",
        ]
        subprocess.run(cmd, check=True)


def detect_backend(preferred: str = "auto") -> str:
    if preferred and preferred != "auto":
        return preferred
    # Try Picamera2 import
    try:
        # Confirm Picamera2 import works
        from picamera2 import Picamera2  # type: ignore
        return "picamera2"
    except Exception:
        pass
    # Fall back to libcamera-still
    return "libcamera-still"


def create_camera(resolution: Tuple[int, int], backend: str = "auto") -> BaseCamera:
    choice = detect_backend(backend)
    if choice == "picamera2":
        try:
            return Picamera2Camera(resolution)
        except Exception:
            # Fallback if Picamera2 cannot acquire the camera
            return LibcameraStillCamera(resolution)
    return LibcameraStillCamera(resolution)
