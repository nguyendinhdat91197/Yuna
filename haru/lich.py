"""Việc chạy theo lịch (lich.toml) và lời nhắc một lần."""

import ctypes
import time
import tomllib
import zipfile
from datetime import datetime, timedelta

from . import kho, luutru, nho
from .cauhinh import FILE_LICH, GOC, NAO, SAO_LUU, bay_gio_chu, gio, lay

_NGAY = {"T2": 0, "T3": 1, "T4": 2, "T5": 3, "T6": 4, "T7": 5, "CN": 6}


def doc_lich() -> list[dict]:
    if not FILE_LICH.exists():
        return []
    return tomllib.loads(FILE_LICH.read_text(encoding="utf-8")).get("viec", [])


def den_gio(luc: datetime, lich: list[dict]) -> list[tuple[dict, str]]:
    """Việc cần chạy lúc này. Máy ngủ lỡ giờ thì vẫn chạy bù trong khoảng tre-toi-da-phut."""
    ra = []
    for v in lich:
        if not v.get("bat", True):
            continue
        ngay_chay = {_NGAY[x] for x in v.get("ngay", list(_NGAY))}
        for lui in (0, 1):
            moc = datetime.combine(luc.date() - timedelta(days=lui), gio(v["gio"]))
            if moc.weekday() in ngay_chay and moc <= luc <= moc + timedelta(minutes=v.get("tre-toi-da-phut", 120)):
                khoa = f"{moc:%Y-%m-%d}"
                if not kho.hoi("SELECT 1 FROM lich_chay WHERE ten=? AND ngay=?", v["ten"], khoa):
                    ra.append((v, khoa))
                break
    return ra


def sao_luu() -> str:
    """Nén bộ nhớ (trừ kho hội thoại) để quay lại được nếu bản tự sửa ban đêm làm hỏng. Giữ 14 bản."""
    SAO_LUU.mkdir(parents=True, exist_ok=True)
    dich = SAO_LUU / f"nao-{datetime.now():%Y%m%d-%H%M%S}.zip"
    with zipfile.ZipFile(dich, "w", zipfile.ZIP_DEFLATED) as z:
        for p in NAO.rglob("*"):
            r = p.relative_to(NAO)
            if p.is_file() and r.parts[0] != "hoi-thoai":
                z.write(p, r)
    for cu in sorted(SAO_LUU.glob("nao-*.zip"))[:-14]:
        cu.unlink()
    return str(dich)


def don_nen() -> None:
    """Phần dọn không cần đến Claude: lưu hội thoại, đếm giờ nhắn tin, sao lưu."""
    luutru.luu_tat_ca()
    nho.ghi_nhip()
    sao_luu()


LENH_MAY = {"don-nen": don_nen}


def chay_viec_lich(v: dict, khoa: str) -> None:
    kho.hoi("INSERT OR IGNORE INTO lich_chay VALUES(?,?,?)", v["ten"], khoa, time.time())
    if v.get("lenh"):
        LENH_MAY[v["lenh"]]()
        return
    de_bai = (GOC / v["de-bai"]).read_text(encoding="utf-8")
    kho.them(
        "viec", loai="lich", tieu_de=v["ten"], model=v.get("model"), gui_ket_qua=int(v.get("gui-ket-qua", True)),
        de_bai=f"[Việc theo lịch: {v['ten']} · {bay_gio_chu()} · không có ai ngồi trước máy]\n\n{de_bai}",
    )  # fmt: skip


def nhac_den_gio() -> None:
    for n in kho.hoi("SELECT * FROM nhac WHERE xong=0 AND luc<=?", time.time()):
        kho.sua("nhac", n["id"], xong=1)
        tre = time.time() - n["luc"]
        ghi_chu = f" (đáng lẽ lúc {datetime.fromtimestamp(n['luc']):%H:%M %d/%m, máy không chạy nên giờ mới nhắc})" if tre > 600 else ""
        if n["kieu"] == "lam":
            kho.them("viec", loai="viec", tieu_de=n["noi_dung"][:60], de_bai=f"[Việc hẹn giờ{ghi_chu}]\n\n{n['noi_dung']}")
        else:
            # Chủ tự hẹn giờ này nên gửi luôn, kể cả trong giờ im.
            kho.gui(f"⏰ {n['noi_dung']}{ghi_chu}")


class _Nguon(ctypes.Structure):
    _fields_ = [("ac", ctypes.c_byte), ("co", ctypes.c_byte), ("pt", ctypes.c_byte), ("x", ctypes.c_byte),
                ("con", ctypes.c_ulong), ("day", ctypes.c_ulong)]  # fmt: skip


def giu_thuc() -> None:
    """Giữ máy không tự ngủ khi đang cắm điện. Chỉ có tác dụng lúc Haru chạy, không đổi cài đặt Windows."""
    k, n = ctypes.windll.kernel32, _Nguon()
    k.GetSystemPowerStatus(ctypes.byref(n))
    lien_tuc, can_may = 0x80000000, 0x00000001
    k.SetThreadExecutionState(lien_tuc | (can_may if n.ac == 1 and lay("nhip", "giu-may-thuc", True) else 0))
