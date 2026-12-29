"""Gọi Telegram Bot API bằng thư viện chuẩn."""

import json
import mimetypes
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from . import bimat

API = "https://api.telegram.org"


class LoiTelegram(Exception):
    """Telegram từ chối yêu cầu (khác với lỗi mạng)."""

    def __init__(self, ma: int, mo_ta: str, cho: int = 0):
        super().__init__(f"{ma}: {mo_ta}")
        self.ma, self.cho = ma, cho


class Bot:
    def __init__(self, token: str | None = None):
        self._token = token or bimat.lay("telegram")
        if not self._token:
            raise RuntimeError("Chưa có token Telegram. Chạy: haru cai-dat")

    def _goi(self, req, cho: float):
        try:
            with urllib.request.urlopen(req, timeout=cho) as r:
                return json.load(r)["result"]
        except urllib.error.HTTPError as e:
            try:
                d = json.load(e)
            except ValueError:
                d = {}
            raise LoiTelegram(
                e.code, d.get("description", "không rõ"), d.get("parameters", {}).get("retry_after", 0)
            ) from None

    def goi(self, ham: str, cho: float = 30, **tham_so):
        du_lieu = json.dumps({k: v for k, v in tham_so.items() if v is not None}).encode()
        req = urllib.request.Request(
            f"{API}/bot{self._token}/{ham}", du_lieu, {"Content-Type": "application/json"}
        )
        return self._goi(req, cho)

    def gui_file(self, chat_id: int, duong_dan: str | Path, chu_thich: str = "", tra_loi_cho: int | None = None):
        p = Path(duong_dan)
        anh = p.suffix.lower() in (".png", ".jpg", ".jpeg") and p.stat().st_size < 9_000_000
        ham, truong = ("sendPhoto", "photo") if anh else ("sendDocument", "document")
        bien = uuid.uuid4().hex
        muc = {"chat_id": str(chat_id)}
        if chu_thich:
            muc["caption"] = chu_thich[:1000]
        if tra_loi_cho:
            muc["reply_parameters"] = json.dumps({"message_id": tra_loi_cho, "allow_sending_without_reply": True})
        than = b"".join(
            f'--{bien}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in muc.items()
        )
        ten = p.name.replace('"', "'")
        loai = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        than += f'--{bien}\r\nContent-Disposition: form-data; name="{truong}"; filename="{ten}"\r\nContent-Type: {loai}\r\n\r\n'.encode()
        than += p.read_bytes() + f"\r\n--{bien}--\r\n".encode()
        req = urllib.request.Request(
            f"{API}/bot{self._token}/{ham}", than, {"Content-Type": f"multipart/form-data; boundary={bien}"}
        )
        return self._goi(req, 300)

    def tai_file(self, file_id: str, thu_muc: Path, ten: str) -> Path:
        """Tải file chủ gửi. Telegram giới hạn bot tải tối đa 20 MB mỗi file."""
        f = self.goi("getFile", file_id=file_id)
        ten = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", ten).strip(" .") or "file"
        if not Path(ten).suffix:
            ten += Path(f["file_path"]).suffix
        dich = thu_muc / ten
        thu_muc.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"{API}/file/bot{self._token}/{f['file_path']}", timeout=300) as r:
            dich.write_bytes(r.read())
        return dich
