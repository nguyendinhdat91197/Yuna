"""Chạy mọi nhóm kiểm thử cùng lúc. Mỗi nhóm một tiến trình, một thư mục tạm riêng nên không đụng nhau.

Chạy: python -X utf8 kiem-thu/chay.py
"""

import re
import subprocess
import sys
import time
from pathlib import Path

DAY = Path(__file__).resolve().parent
nhom = re.findall(r"^class (\w+)\(unittest\.TestCase\)", (DAY / "test_haru.py").read_text(encoding="utf-8"), re.M)
bd = time.time()
chay = {
    n: subprocess.Popen(
        [sys.executable, "-X", "utf8", "-m", "unittest", "-b", f"test_haru.{n}"],
        cwd=DAY, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
    )
    for n in nhom
}  # fmt: skip
hong = 0
for n, p in chay.items():
    ra = p.communicate(timeout=180)[0]
    so = re.search(r"Ran (\d+) test", ra)
    print(f"{'ĐẠT ' if p.returncode == 0 else 'HỎNG'} {n} ({so[1] if so else '?'} bài)")
    if p.returncode:
        hong += 1
        print(ra)
print(f"{len(nhom) - hong}/{len(nhom)} nhóm đạt, {time.time() - bd:.0f} giây")
sys.exit(bool(hong))
