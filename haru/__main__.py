"""Dòng lệnh `haru`: dùng chung cho chủ (cài đặt) và cho chính các session Claude (nhắn tin, giao việc...)."""

import argparse
import getpass
import json
import msvcrt
import os
import re
import secrets
import subprocess
import sys
import time
import winreg
from datetime import datetime, timedelta
from pathlib import Path

from . import bimat, cauhinh, kho, luutru, nho
from .cauhinh import GOC, NAO, SETTINGS

KHOA_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
# Kèm tên thư mục cài, để hai bản Haru trên cùng máy không ghi đè mục tự chạy của nhau.
TEN_TU_CHAY = f"Haru - {GOC.name}"


def _noi_dung(a) -> str:
    """Lấy nội dung từ --file, từ tham số, hoặc từ stdin nếu tham số là '-'."""
    if getattr(a, "file", None):
        return Path(a.file).read_text(encoding="utf-8-sig").strip()
    s = " ".join(a.noi_dung or []).strip()
    return sys.stdin.read().strip() if s == "-" else s


def _luc(s: str) -> datetime:
    """'2026-12-30 15:00', '15:00' (hôm nay, qua giờ thì là mai), '+30p', '+2h'."""
    nay = datetime.now()
    if s.startswith("+") and s[-1] in "ph" and s[1:-1].isdigit():
        return nay + timedelta(**{"minutes" if s[-1] == "p" else "hours": int(s[1:-1])})
    if len(s) <= 5 and ":" in s:
        d = datetime.combine(nay.date(), cauhinh.gio(s))
        return d if d > nay else d + timedelta(days=1)
    d = datetime.fromisoformat(s)
    if d.tzinfo:
        d = d.astimezone().replace(tzinfo=None)
    if d < nay:
        raise SystemExit(f"Giờ này đã qua: {d:%H:%M %d/%m/%Y}")
    return d


# ---------- Lệnh cho session Claude ----------


def nhan(a):
    kho.gui(_noi_dung(a), session_id=os.environ.get("CLAUDE_CODE_SESSION_ID"), chu_dong=a.chu_dong)
    print("Đã xếp hàng gửi." + (" Đang giờ im nên sáng mới gửi." if a.chu_dong and cauhinh.dang_im() else ""))


def gui_file(a):
    p = Path(a.duong_dan).resolve()
    if not p.is_file():
        raise SystemExit(f"Không thấy file: {p}")
    if p.stat().st_size > 50_000_000:
        raise SystemExit("File trên 50 MB, Telegram không cho bot gửi. Hãy để vào OneDrive rồi gửi đường dẫn.")
    kho.gui(a.chu_thich or "", file=str(p), session_id=os.environ.get("CLAUDE_CODE_SESSION_ID"))
    print("Đã xếp hàng gửi file.")


def giao(a):
    if kho.hoi("SELECT COUNT(*) FROM viec WHERE trang_thai='cho'")[0][0] >= 20:
        raise SystemExit("Đang có 20 việc chờ. Đợi bớt rồi giao tiếp, tránh việc đẻ ra việc không dừng.")
    nd = _noi_dung(a)
    if not nd:
        raise SystemExit("Thiếu đề bài.")
    sau = ",".join(x.strip().lstrip("#") for x in (a.sau or "").split(",") if x.strip())
    id_ = kho.them(
        "viec", loai="viec", tieu_de=(a.tieu_de or nd)[:60], de_bai=nd, sau=sau, thu_muc=a.thu_muc, model=a.model,
        gui_ket_qua=int(not a.im), chat_id=int(kho.meta("chu_id") or 0),
    )  # fmt: skip
    print(f"Đã giao việc #{id_}" + (f", chạy sau khi xong #{sau}" if sau else ""))


def nhac(a):
    luc = _luc(a.luc)
    id_ = kho.them("nhac", luc=luc.timestamp(), noi_dung=_noi_dung(a), kieu="lam" if a.lam else "nhan")
    print(f"Lời nhắc #{id_} lúc {luc:%H:%M %d/%m/%Y}")


def huy_nhac(a):
    kho.sua("nhac", a.id, xong=1)
    print("Đã hủy.")


def tim(a):
    kq = nho.tim(" ".join(a.tu_khoa), a.so)
    for k in kq:
        print(f"- {k['luc']} | {'chủ' if k['vai'] == 'user' else 'Haru'}: {k['doan']}\n  {k['file']}")
    if not kq:
        print("Không thấy gì trong kho hội thoại cũ.")


def khong_duoc_bo(p: Path) -> bool:
    """Gốc ổ đĩa, thư mục người dùng, thư mục Haru, kho nhớ và mọi thư mục chứa chúng thì không được dời."""
    return p == Path(p.anchor) or any(x.resolve().is_relative_to(p) for x in (GOC, NAO, Path.home()))


def bo(a):
    """Xóa kiểu lấy lại được: chuyển vào thùng rác của Haru."""
    for d in a.duong_dan:
        p = Path(d).resolve()
        if not p.exists():
            print(f"Không có: {p}")
            continue
        if khong_duoc_bo(p):
            raise SystemExit(f"Không được bỏ thư mục này: {p}")
        print(f"Đã chuyển vào thùng rác: {cauhinh.vao_thung_rac(p)}")


def quen(a):
    for sid in a.session:
        da_bo = luutru.quen(sid)
        print(f"{sid}: " + (f"đã bỏ {len(da_bo)} file vào thùng rác và gỡ khỏi chỉ mục" if da_bo else "không thấy trong kho"))


def viec_den_han(a):
    ds = nho.viec_den_han(a.ngay)
    for v in ds:
        con = f"quá hạn {-v['con']} ngày" if v["con"] < 0 else "hôm nay" if v["con"] == 0 else f"còn {v['con']} ngày"
        print(f"- {v['ten']} | hạn {v['han']:%d/%m/%Y} ({con})" + (f" | giao {v['giao']}" if v["giao"] else "") + f" | {v['file']}")
    if not ds:
        print(f"Không có việc nào đến hạn trong {a.ngay} ngày tới.")


def luu_tru(a):
    print(f"Đã lưu {luutru.luu_tat_ca()} hội thoại vào {NAO / 'hoi-thoai'}")


def trang_thai(a):
    from .cau import trang_thai as tt

    print(tt())


# ---------- Cài đặt (chủ tự chạy trong cửa sổ PowerShell) ----------


def ghi_settings() -> Path:
    """Ghi hook vào .claude/settings.json, dùng đường dẫn tuyệt đối tới Python của máy này."""
    py, hook = sys.executable.replace("pythonw.exe", "python.exe"), str(GOC / "hook.py")

    def h(*ts, giay=30, **khac):
        return {"type": "command", "command": py, "args": ["-I", "-X", "utf8", hook, *ts], "timeout": giay, **khac}

    cho = int(60 * float(cauhinh.lay("an-toan", "cho-duyet-phut", 15))) + 60
    canh_vao = "Bash|PowerShell|Monitor|Write|Edit|NotebookEdit|mcp__.*"
    d = json.loads(SETTINGS.read_text(encoding="utf-8")) if SETTINGS.exists() else {}
    d.update(
        autoCompactEnabled=False,
        cleanupPeriodDays=365,
        hooks={
            "SessionStart": [{"hooks": [h("dau-phien", x) for x in ("loi", "ho-so", "bai-hoc", "hien-trang")]}],
            "UserPromptSubmit": [{"hooks": [h("goi-nho")]}],
            # onFailure=block: bộ canh hỏng thì chặn, không cho lọt.
            "PreToolUse": [{"matcher": canh_vao, "hooks": [h("canh", giay=cho, onFailure="block")]}],
            "PermissionRequest": [{"hooks": [h("xin-quyen", giay=cho)]}],
            "Stop": [{"hooks": [h("luu-tru", giay=60)]}],
        },
    )
    q = d.setdefault("permissions", {})
    q["deny"] = sorted({
        *q.get("deny", []), "Read(./du-lieu/bi-mat.bin)", "Read(./du-lieu/token-telegram.txt)", "Read(~/.claude/.credentials.json)",
    })  # fmt: skip
    q["allow"] = sorted({*q.get("allow", []), "PowerShell(haru *)", "Bash(haru *)"})
    SETTINGS.parent.mkdir(exist_ok=True)
    SETTINGS.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    return SETTINGS


def cai_hook(a):
    print(f"Đã ghi {ghi_settings()}")


def _vua_chep() -> str:
    """Chữ đang nằm trong bộ nhớ tạm của Windows. Chỉ đọc khi chủ bấm Enter ở bước token."""
    import tkinter

    try:
        r = tkinter.Tk()
        r.withdraw()
        try:
            return r.clipboard_get()
        finally:
            r.destroy()
    except tkinter.TclError:
        return ""  # chưa chép gì, hoặc thứ vừa chép không phải chữ


# Lấy đúng phần token, phòng khi chép cả câu của BotFather hoặc lúc dán bị lẫn ký tự điều khiển.
MAU_TOKEN = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")


def _thu_token(token: str):
    """Hỏi Telegram xem token dùng được không. Trả về (bot, thông tin bot) hoặc None kèm lời báo."""
    from .telegram import Bot, LoiTelegram

    try:
        bot = Bot(token)
        return bot, bot.goi("getMe")
    except LoiTelegram:
        print("   Telegram không nhận token này, thử lại nhé.", flush=True)
    except OSError as e:
        print(f"   Không kết nối được Telegram ({e}). Kiểm tra mạng rồi thử lại nhé.", flush=True)
    return None


def _mo_notepad(p: Path) -> None:
    subprocess.Popen(["notepad.exe", str(p)])


def _token_tu_go():
    print("1. Mở Telegram, tìm @BotFather, gửi /newbot rồi làm theo. BotFather sẽ đưa một token.")
    while True:
        dan = getpass.getpass("2. Chép (copy) token trong Telegram, rồi bấm Enter ở đây. Không cần dán: ")
        t = MAU_TOKEN.search(dan) or MAU_TOKEN.search(_vua_chep())
        if not t:
            print("   Chưa thấy token trong phần vừa chép. Token có dạng 1234567890:AAE... Chép lại rồi bấm Enter nhé.")
            continue
        print("   Đã thấy token, đang hỏi Telegram...")
        if kq := _thu_token(t[0]):
            return t[0], *kq


def _token_tu_file(phut: float = 60):
    """Chủ điền token vào file rồi lưu. Dùng xong thì xóa file, token chỉ còn trong kho mã hóa."""
    f = cauhinh.DU_LIEU / "token-telegram.txt"
    f.write_text(
        "Dán token của bot vào dòng trống bên dưới, rồi bấm Ctrl+S để lưu.\n"
        "Lưu xong Haru tự nhận và tự xóa file này.\n\n\n",
        encoding="utf-8-sig",
    )
    _mo_notepad(f)
    print(f"Đang chờ chủ điền token vào {f}", flush=True)
    da_thu, han = {}, time.time() + phut * 60
    try:
        while time.time() < han:
            time.sleep(1)
            try:
                t = MAU_TOKEN.search(f.read_text(encoding="utf-8-sig", errors="replace"))
            except OSError:
                continue  # Notepad đang ghi dở
            # Token bị từ chối thì đợi chủ sửa; 30 giây sau mới thử lại cái cũ, phòng khi lỗi là do mạng.
            if t and time.time() - da_thu.get(t[0], 0) > 30:
                da_thu[t[0]] = time.time()
                if kq := _thu_token(t[0]):
                    return t[0], *kq
        raise SystemExit("Hết giờ chờ, chưa thấy token hợp lệ trong file.")
    finally:
        f.write_text("", encoding="utf-8")
        f.unlink()


def cai_dat(a):
    cauhinh.khoi_tao()
    cauhinh.tao_thu_muc()
    ghi_settings()
    print(f"Kho nhớ: {NAO}  (đổi chỗ thì sửa cau-hinh.toml rồi chạy lại lệnh này)", flush=True)
    tu_file = getattr(a, "tu_file", False)
    token, bot, toi = _token_tu_file() if tu_file else _token_tu_go()
    bimat.dat("telegram", token)
    ma = f"{secrets.randbelow(900000) + 100000}"
    phut = 30 if tu_file else 10
    print(f"\n3. Mở t.me/{toi['username']} rồi gửi đúng mã này cho bot: {ma}")
    print(f"   Haru chỉ nghe tài khoản gửi đúng mã. Đang chờ (tối đa {phut} phút)...", flush=True)
    if tu_file:
        g = cauhinh.DU_LIEU / "buoc-tiep-theo.txt"
        g.write_text(
            f"Đã nhận token của bot @{toi['username']}.\n\nCòn một bước để bot biết bạn là chủ:\n"
            f"mở bot @{toi['username']} trên Telegram, bấm Start, rồi gửi mã này:\n\n{ma}\n\nMã dùng được trong {phut} phút.\n",
            encoding="utf-8-sig",
        )
        _mo_notepad(g)
    moc, han = 0, time.time() + phut * 60
    while time.time() < han:
        try:
            moi = bot.goi("getUpdates", cho=40, offset=moc, timeout=25, allowed_updates=["message"])
        except OSError:
            time.sleep(3)  # mạng chập chờn thì đợi rồi hỏi tiếp, không bỏ cuộc giữa chừng
            continue
        for u in moi:
            moc = u["update_id"] + 1
            m = u.get("message") or {}
            if (m.get("text") or "").strip() == ma and m["chat"]["type"] == "private":
                kho.dat_meta("chu_id", m["from"]["id"])
                kho.dat_meta("moc_tin", moc)
                bot.goi("setMyCommands", commands=[
                    {"command": "viec", "description": "Mở việc chạy ngầm"},
                    {"command": "trangthai", "description": "Đang chạy gì"},
                    {"command": "dung", "description": "Dừng việc"},
                    {"command": "moi", "description": "Chốt lại, mở cuộc mới"},
                    {"command": "tim", "description": "Tra hội thoại cũ"},
                    {"command": "lich", "description": "Lịch chạy và lời nhắc"},
                    {"command": "trogiup", "description": "Cách dùng"},
                ])  # fmt: skip
                bot.goi("sendMessage", chat_id=m["chat"]["id"], text="Đã ghép xong. Từ giờ mình chỉ nghe bạn thôi.")
                print("\nGhép xong.", flush=True)
                if tu_file:
                    g.unlink(missing_ok=True)  # mã đã dùng rồi, để lại chỉ gây rối
                    bat(a)
                    return
                if input("4. Cho Haru tự chạy mỗi khi bật máy? (c/k): ").strip().lower().startswith("c"):
                    _tu_chay(True)
                if input("5. Bật Haru ngay bây giờ? (c/k): ").strip().lower().startswith("c"):
                    bat(a)
                return
    raise SystemExit("Hết giờ chờ. Chạy lại: haru cai-dat")


def dang_chay() -> bool:
    """Tiến trình chính có đang giữ khóa không."""
    try:
        with open(cauhinh.DU_LIEU / "haru.lock", "w") as f:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        return False
    except OSError:
        return True


def _da_cai() -> None:
    if not kho.meta("chu_id") or "telegram" not in bimat.ten_co_san():
        raise SystemExit("Chưa ghép Telegram. Chạy trước: haru cai-dat")


def bat(a):
    from .cau import mo_ngam

    _da_cai()
    if dang_chay():
        raise SystemExit("Haru đang chạy rồi.")
    p = mo_ngam()
    time.sleep(3)
    if p.poll() is not None:
        raise SystemExit(f"Haru không bật được. Xem lỗi ở {cauhinh.NHAT_KY / 'haru.log'}")
    print("Haru đang chạy ngầm. Nhắn thử cho bot nhé.")


def tat(a):
    if not dang_chay():
        raise SystemExit("Haru đang không chạy.")
    kho.dat_meta("yeu_cau", "tat")
    for _ in range(40):
        time.sleep(0.5)
        if not dang_chay():
            print("Đã tắt Haru.")
            return
    raise SystemExit("Haru chưa chịu tắt sau 20 giây. Xem log để biết lý do.")


def khoi_dong_lai(a):
    if not dang_chay():
        return bat(a)
    kho.dat_meta("yeu_cau", "lai")
    print("Haru sẽ khởi động lại ngay khi các việc đang chạy xong.")


def _tu_chay(bat_len: bool) -> None:
    from .cau import lenh_ngam

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KHOA_RUN, 0, winreg.KEY_SET_VALUE) as k:
        if bat_len:
            winreg.SetValueEx(k, TEN_TU_CHAY, 0, winreg.REG_SZ, subprocess.list2cmdline(lenh_ngam()))
        else:
            try:
                winreg.DeleteValue(k, TEN_TU_CHAY)
            except FileNotFoundError:
                pass
    print("Đã bật tự chạy khi mở máy." if bat_len else "Đã tắt tự chạy.")


def tu_chay(a):
    _tu_chay(a.gi == "bat")


def chay(a):
    from .cau import khoi_dong

    _da_cai()
    khoi_dong()


def main() -> None:
    p = argparse.ArgumentParser(prog="haru", description="Trợ lý Haru")
    s = p.add_subparsers(dest="lenh", required=True)

    def lenh(ten, ham, giup):
        x = s.add_parser(ten, help=giup)
        x.set_defaults(ham=ham)
        return x

    def co_noi_dung(x):
        x.add_argument("noi_dung", nargs="*")
        x.add_argument("--file", help="đọc nội dung từ file .md/.txt (nên dùng khi dài hoặc có dấu ngoặc kép)")

    x = lenh("nhan", nhan, "nhắn chủ qua Telegram")
    co_noi_dung(x)
    x.add_argument("--chu-dong", action="store_true", help="tin tự nhắn, đợi hết giờ im mới gửi")
    x = lenh("gui-file", gui_file, "gửi file cho chủ qua Telegram")
    x.add_argument("duong_dan")
    x.add_argument("--chu-thich")
    x = lenh("giao", giao, "mở một session khác chạy song song")
    co_noi_dung(x)
    x.add_argument("--tieu-de")
    x.add_argument("--sau", help="số các việc phải xong trước, ví dụ 12,13")
    x.add_argument("--thu-muc", help="cho session đó làm việc thêm ở thư mục này")
    x.add_argument("--model")
    x.add_argument("--im", action="store_true", help="xong không báo chủ")
    x = lenh("nhac", nhac, "hẹn giờ nhắc, hoặc hẹn giờ làm")
    x.add_argument("luc", help="'2026-12-30 15:00', '15:00', '+30p', '+2h'")
    co_noi_dung(x)
    x.add_argument("--lam", action="store_true", help="đến giờ thì mở session làm việc này, thay vì chỉ nhắn")
    x = lenh("huy-nhac", huy_nhac, "hủy một lời nhắc")
    x.add_argument("id", type=int)
    x = lenh("tim", tim, "tra kho hội thoại cũ")
    x.add_argument("tu_khoa", nargs="+")
    x.add_argument("--so", type=int, default=8)
    x = lenh("bo", bo, "xóa kiểu lấy lại được (vào thùng rác của Haru)")
    x.add_argument("duong_dan", nargs="+")
    x = lenh("quen", quen, "bỏ hẳn một hội thoại khỏi kho nhớ (vào thùng rác)")
    x.add_argument("session", nargs="+", help="mã session, ghi ở đầu file trong hoi-thoai")
    x = lenh("viec-den-han", viec_den_han, "việc sắp đến hạn")
    x.add_argument("--ngay", type=int, default=3)
    lenh("luu-tru", luu_tru, "lưu mọi hội thoại của Haru vào kho")
    lenh("trang-thai", trang_thai, "đang chạy gì")
    x = lenh("cai-dat", cai_dat, "cài đặt lần đầu")
    x.add_argument("--tu-file", action="store_true", help="chủ điền token vào file Notepad thay vì gõ ở đây; ghép xong thì bật luôn")
    lenh("cai-hook", cai_hook, "ghi lại hook vào .claude/settings.json")
    lenh("bat", bat, "bật Haru chạy ngầm")
    lenh("tat", tat, "tắt Haru")
    lenh("khoi-dong-lai", khoi_dong_lai, "khởi động lại để nhận code hoặc cấu hình mới")
    lenh("chay", chay, "chạy Haru ngay trong cửa sổ này")
    x = lenh("tu-chay", tu_chay, "tự chạy khi mở máy")
    x.add_argument("gi", choices=["bat", "tat"])

    from . import google

    google.them_lenh(s)

    a = p.parse_args()
    cauhinh.tao_thu_muc()
    a.ham(a)


if __name__ == "__main__":
    main()
