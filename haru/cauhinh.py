"""Đường dẫn và cấu hình dùng chung."""

import glob
import os
import shutil
import tomllib
from datetime import datetime, time
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
# HARU_CAU_HINH, HARU_NAO, HARU_DU_LIEU chỉ dùng khi kiểm thử, để không đụng dữ liệu thật.
FILE_CAU_HINH = Path(os.environ.get("HARU_CAU_HINH") or GOC / "cau-hinh.toml")


def _doc() -> dict:
    try:
        with open(FILE_CAU_HINH, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        return {}


_CH = _doc()


def lay(muc: str, khoa: str, mac_dinh=None):
    return _CH.get(muc, {}).get(khoa, mac_dinh)


NAO = Path(os.environ.get("HARU_NAO") or os.path.expandvars(lay("duong-dan", "nao") or "~/Haru-kho-nho")).expanduser()
DU_LIEU = Path(os.environ.get("HARU_DU_LIEU") or GOC / "du-lieu")
DB = DU_LIEU / "haru.db"
NHAN = DU_LIEU / "nhan"
NHAT_KY = DU_LIEU / "nhat-ky"
THUNG_RAC = DU_LIEU / "thung-rac"
SAO_LUU = DU_LIEU / "sao-luu"
SETTINGS = GOC / ".claude" / "settings.json"
FILE_LICH = Path(os.environ.get("HARU_LICH") or GOC / "lich.toml")

THU = ["thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật"]


def tao_thu_muc() -> None:
    for d in (DU_LIEU, NHAN, NHAT_KY, THUNG_RAC, SAO_LUU, DU_LIEU / "tam"):
        d.mkdir(parents=True, exist_ok=True)


def khoi_tao() -> None:
    """Lần đầu cài: tạo cau-hinh.toml và kho nhớ từ bản mẫu. File đã có thì không đụng tới."""
    if not FILE_CAU_HINH.exists():
        shutil.copy(GOC / "cau-hinh.mau.toml", FILE_CAU_HINH)
    mau = GOC / "kho-nho-mau"
    for p in mau.rglob("*"):
        dich = NAO / p.relative_to(mau)
        if p.is_file() and not dich.exists():
            dich.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, dich)


def vao_thung_rac(p: Path) -> Path:
    """Chuyển file hoặc thư mục vào thùng rác của Haru, kèm ghi chú chỗ cũ để còn trả lại được."""
    dich = THUNG_RAC / f"{datetime.now():%Y%m%d-%H%M%S-%f}" / p.name
    dich.parent.mkdir(parents=True)
    (dich.parent / "_goc.txt").write_text(str(p), encoding="utf-8")
    shutil.move(p, dich)
    return dich


def tim_claude() -> str | None:
    """Tìm claude.exe: cấu hình, rồi PATH, rồi các chỗ cài quen thuộc."""
    ch = os.environ.get("HARU_CLAUDE") or lay("duong-dan", "claude")
    if ch:
        return ch
    thay = shutil.which("claude.exe") or shutil.which("claude")
    if thay:
        return thay
    local = os.environ.get("LOCALAPPDATA", "")
    ung_vien = [
        *glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages", "Anthropic.ClaudeCode*", "claude.exe")),
        str(Path.home() / ".local" / "bin" / "claude.exe"),
    ]
    return next((u for u in ung_vien if os.path.exists(u)), None)


def gio(chuoi: str) -> time:
    h, m = chuoi.split(":")
    return time(int(h), int(m))


def dang_im(luc: datetime | None = None) -> bool:
    """Đang trong khung giờ không nên chủ động nhắn?"""
    t = (luc or datetime.now()).time()
    tu, den = gio(lay("nhip", "im-tu", "23:00")), gio(lay("nhip", "im-den", "06:30"))
    if tu == den:
        return False
    return (tu <= t < den) if tu < den else (t >= tu or t < den)


def bay_gio_chu(luc: datetime | None = None) -> str:
    d = luc or datetime.now()
    return f"{d:%H:%M} {THU[d.weekday()]}, {d:%d/%m/%Y}"
