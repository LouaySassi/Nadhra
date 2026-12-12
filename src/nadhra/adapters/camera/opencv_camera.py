import os

# Windows can take over ten seconds to open a webcam without this. OpenCV reads it on import.
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")

from eyetrax.utils.screen import get_screen_size  # noqa: E402
from eyetrax.utils.video import camera  # noqa: E402

__all__ = ["camera", "get_screen_size"]
