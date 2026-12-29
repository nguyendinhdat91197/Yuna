"""Cất token bằng DPAPI của Windows: file chỉ mở được bằng đúng tài khoản Windows này."""

import ctypes
import json
import os
from ctypes import wintypes

from .cauhinh import DU_LIEU

FILE = DU_LIEU / "bi-mat.bin"


class _Blob(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("pb", ctypes.POINTER(ctypes.c_char))]


def _dpapi(ham: str, du_lieu: bytes) -> bytes:
    dem = ctypes.create_string_buffer(du_lieu, len(du_lieu))
    vao, ra = _Blob(len(du_lieu), ctypes.cast(dem, ctypes.POINTER(ctypes.c_char))), _Blob()
    f = getattr(ctypes.WinDLL("crypt32", use_last_error=True), ham)
    # 1 = CRYPTPROTECT_UI_FORBIDDEN
    if not f(ctypes.byref(vao), None, None, None, None, 1, ctypes.byref(ra)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(ra.pb, ra.cb)
    finally:
        k = ctypes.WinDLL("kernel32")
        k.LocalFree.argtypes = [ctypes.c_void_p]
        k.LocalFree(ctypes.cast(ra.pb, ctypes.c_void_p))


def _tat_ca() -> dict:
    if not FILE.exists():
        return {}
    return json.loads(_dpapi("CryptUnprotectData", FILE.read_bytes()).decode("utf-8"))


def lay(ten: str, mac_dinh=None):
    return _tat_ca().get(ten, mac_dinh)


def dat(ten: str, gia_tri) -> None:
    d = _tat_ca()
    if gia_tri is None:
        d.pop(ten, None)
    else:
        d[ten] = gia_tri
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tam = FILE.with_suffix(f".{os.getpid()}.tmp")
    tam.write_bytes(_dpapi("CryptProtectData", json.dumps(d, ensure_ascii=False).encode("utf-8")))
    os.replace(tam, FILE)


def ten_co_san() -> list[str]:
    return sorted(_tat_ca())
