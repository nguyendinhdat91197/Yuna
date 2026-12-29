"""Cơ sở dữ liệu SQLite cục bộ: trạng thái, hàng chờ, chỉ mục tra cứu hội thoại.

Để ở máy chứ không để trên OneDrive, vì SQLite bị đồng bộ giữa chừng rất dễ hỏng.
Mất file này cũng không mất bộ nhớ: chỉ mục dựng lại được từ các file .md.
"""

import sqlite3
import time
from contextlib import contextmanager

from . import cauhinh

_BANG = """
CREATE TABLE IF NOT EXISTS meta(khoa TEXT PRIMARY KEY, gia_tri TEXT);

-- loai: chinh (chat chính) | viec (chạy ngầm) | lich (theo lịch)
-- trang_thai: cho | chay | xong | loi | dung
CREATE TABLE IF NOT EXISTS viec(
  id INTEGER PRIMARY KEY AUTOINCREMENT, loai TEXT NOT NULL, tieu_de TEXT, de_bai TEXT NOT NULL,
  trang_thai TEXT NOT NULL DEFAULT 'cho', session_id TEXT, tiep_session INTEGER DEFAULT 0,
  sau TEXT DEFAULT '', thu_muc TEXT, model TEXT, chat_id INTEGER, tra_loi_cho INTEGER,
  gui_ket_qua INTEGER DEFAULT 1, pid INTEGER, tien_do TEXT, ket_qua TEXT, token INTEGER, chi_phi REAL,
  da_bao_chinh INTEGER DEFAULT 0, tao_luc REAL, bat_dau REAL, xong_luc REAL);

-- Tin Haru gửi đi; tiến trình chính là nơi duy nhất nói chuyện với Telegram.
CREATE TABLE IF NOT EXISTS hop_di(
  id INTEGER PRIMARY KEY AUTOINCREMENT, noi_dung TEXT, file TEXT, session_id TEXT, tra_loi_cho INTEGER,
  chu_dong INTEGER DEFAULT 0, da_gui INTEGER DEFAULT 0, so_loi INTEGER DEFAULT 0, tao_luc REAL);

-- Tin nhắn Telegram nào thuộc session nào, để bấm trả lời vào tin cũ là nói tiếp đúng session đó.
CREATE TABLE IF NOT EXISTS tin_session(message_id INTEGER PRIMARY KEY, session_id TEXT NOT NULL);

-- trang_thai: cho | dong_y | tu_choi | het_gio
-- hanh_dong: có thì tiến trình chính tự làm khi chủ duyệt; không có thì đang có session đứng đợi câu trả lời.
CREATE TABLE IF NOT EXISTS duyet(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ly_do TEXT, chi_tiet TEXT, session_id TEXT, hanh_dong TEXT,
  trang_thai TEXT NOT NULL DEFAULT 'cho', message_id INTEGER, tao_luc REAL, han REAL);

-- kieu: nhan (gửi nguyên văn) | lam (mở session làm việc này)
CREATE TABLE IF NOT EXISTS nhac(
  id INTEGER PRIMARY KEY AUTOINCREMENT, luc REAL NOT NULL, noi_dung TEXT NOT NULL,
  kieu TEXT NOT NULL DEFAULT 'nhan', xong INTEGER DEFAULT 0, tao_luc REAL);

CREATE TABLE IF NOT EXISTS lich_chay(ten TEXT, ngay TEXT, luc REAL, PRIMARY KEY(ten, ngay));
CREATE TABLE IF NOT EXISTS nhip(luc REAL, thu INTEGER, gio INTEGER);
CREATE TABLE IF NOT EXISTS da_nap(session_id TEXT, duong_dan TEXT, sua_luc REAL, PRIMARY KEY(session_id, duong_dan));
CREATE TABLE IF NOT EXISTS luu_tru(session_id TEXT PRIMARY KEY, duong_dan TEXT, kich_thuoc INTEGER, luc REAL);

CREATE VIRTUAL TABLE IF NOT EXISTS tim USING fts5(
  khong_dau, goc UNINDEXED, vai UNINDEXED, luc UNINDEXED, session_id UNINDEXED, tokenize='unicode61');
"""


def ket_noi() -> sqlite3.Connection:
    cauhinh.DU_LIEU.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(cauhinh.DB, timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=30000")
    if c.execute("PRAGMA user_version").fetchone()[0] < 1:
        c.executescript(_BANG)
        c.execute("PRAGMA user_version=1")
    return c


@contextmanager
def mo():
    c = ket_noi()
    try:
        yield c
    finally:
        c.close()


def meta(khoa: str, mac_dinh: str | None = None) -> str | None:
    with mo() as c:
        r = c.execute("SELECT gia_tri FROM meta WHERE khoa=?", (khoa,)).fetchone()
    return r[0] if r else mac_dinh


def dat_meta(khoa: str, gia_tri: str | None) -> None:
    with mo() as c:
        if gia_tri is None:
            c.execute("DELETE FROM meta WHERE khoa=?", (khoa,))
        else:
            c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (khoa, str(gia_tri)))


def them(bang: str, **cot) -> int:
    cot.setdefault("tao_luc", time.time())
    ten = ",".join(cot)
    with mo() as c:
        return c.execute(f"INSERT INTO {bang}({ten}) VALUES({','.join('?' * len(cot))})", tuple(cot.values())).lastrowid


def sua(bang: str, id_: int, **cot) -> None:
    with mo() as c:
        c.execute(f"UPDATE {bang} SET {','.join(f'{k}=?' for k in cot)} WHERE id=?", (*cot.values(), id_))


def hoi(sql: str, *tham_so) -> list[sqlite3.Row]:
    with mo() as c:
        return c.execute(sql, tham_so).fetchall()


def gui(noi_dung: str = "", *, file: str | None = None, session_id=None, tra_loi_cho=None, chu_dong=False) -> int:
    """Xếp một tin vào hàng chờ gửi Telegram."""
    return them(
        "hop_di",
        noi_dung=noi_dung,
        file=file,
        session_id=session_id,
        tra_loi_cho=tra_loi_cho,
        chu_dong=int(chu_dong),
    )
