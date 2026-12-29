"""Chạy Haru ngầm, không hiện cửa sổ. Lỗi được ghi vào du-lieu/nhat-ky/haru.log."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from haru.cau import khoi_dong  # noqa: E402

khoi_dong(doi=20 if "--doi" in sys.argv else 0)
