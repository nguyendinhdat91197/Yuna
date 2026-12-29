"""Xin chủ duyệt qua Telegram rồi chờ câu trả lời. Không trả lời kịp thì coi như không duyệt."""

import os
import time

from . import kho
from .cauhinh import lay

TU_DONG = bool(os.environ.get("HARU_VIEC"))  # session do Haru mở


def xin(ly_do: str, chi_tiet: str, session_id: str | None = None) -> str:
    """Trả về 'dong_y', 'tu_choi' hoặc 'het_gio'."""
    han = time.time() + 60 * float(lay("an-toan", "cho-duyet-phut", 15))
    id_ = kho.them("duyet", ly_do=ly_do, chi_tiet=chi_tiet, session_id=session_id, han=han)
    while time.time() < han:
        tt = kho.hoi("SELECT trang_thai FROM duyet WHERE id=?", id_)[0][0]
        if tt != "cho":
            return tt
        time.sleep(0.7)
    with kho.mo() as c:
        # Chỉ đóng nếu vẫn đang chờ, phòng khi chủ bấm đúng giây cuối.
        c.execute("UPDATE duyet SET trang_thai='het_gio' WHERE id=? AND trang_thai='cho'", (id_,))
        return c.execute("SELECT trang_thai FROM duyet WHERE id=?", (id_,)).fetchone()[0]


LOI_NHAN = {
    "dong_y": "Chủ đã bấm duyệt trên Telegram.",
    "tu_choi": "Chủ đã từ chối thao tác này trên Telegram. Đừng tìm cách khác để làm cùng việc đó; báo lại và hỏi chủ muốn thế nào.",
    "het_gio": "Chủ chưa trả lời kịp nên thao tác không được làm. Bỏ qua bước này, làm tiếp phần còn lại và ghi rõ trong báo cáo là đang chờ duyệt.",
}
