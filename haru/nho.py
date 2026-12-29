"""Gợi nhớ: nhắc đến người/việc nào thì nạp đúng file đó, chưa có trong file thì tra kho hội thoại cũ."""

import re
from datetime import date, datetime, timedelta
from pathlib import Path

from . import kho
from .cauhinh import NAO, bay_gio_chu
from .vanban import bo_dau, cat, co_cum, doc_dau, tach_chu

# Claude Code chỉ nhận 10.000 ký tự cho mỗi lần hook chèn, nên chừa lề.
TOI_DA = 9500
TOI_DA_MOT_FILE = 4000

_DAU_HIEU_HOI_CHUYEN_CU = [
    "hôm trước", "lần trước", "hôm nọ", "hồi trước", "trước đây", "tuần trước", "tháng trước", "năm ngoái",
    "đã nói", "đã bảo", "đã dặn", "đã chốt", "chốt rồi", "nói rồi", "từng nói", "nhớ không", "còn nhớ", "nhớ lại",
]  # fmt: skip
_CHU_THUA = set(
    "anh chi em toi minh ban la va cua cho voi thi ma o di da dang se duoc khong co mot nhung cac nay kia do gi nao "
    "sao the vay nhe nha a oi roi lai hay de khi trong ngoai ve tu den bi boi cung chi vi neu hom lan truoc nho noi "
    "bao chot con viec cai haru giup".split()
)


def _cac_file(thu_muc: str) -> list[Path]:
    return sorted(p for p in (NAO / thu_muc).glob("*.md") if not p.name.startswith("_"))


def _ten_goi(p: Path, dau: dict) -> list[str]:
    khac = dau.get("goi-khac") or []
    return [x for x in [dau.get("ten") or p.stem.replace("-", " "), *([khac] if isinstance(khac, str) else khac)] if x]


def tim(cau: str, toi_da: int = 5, bo_session: str | None = None) -> list[dict]:
    """Tra kho hội thoại cũ, không phân biệt dấu."""
    chu = [w for w in tach_chu(bo_dau(cau)) if w not in _CHU_THUA and len(w) > 1]
    if not chu:
        return []
    truy_van = " OR ".join(f'"{w}"' for w in dict.fromkeys(chu[:20]))
    dong = kho.hoi(
        "SELECT goc, vai, tim.luc AS luc, duong_dan FROM tim LEFT JOIN luu_tru ON luu_tru.session_id = tim.session_id "
        "WHERE tim MATCH ? AND tim.session_id IS NOT ? ORDER BY bm25(tim) LIMIT ?",
        truy_van, bo_session, toi_da,
    )  # fmt: skip
    ra = []
    for d in dong:
        goc = " ".join(d["goc"].split())
        vi_tri = min((i for w in chu if (i := bo_dau(goc).find(w)) >= 0), default=0)
        dau = max(0, vi_tri - 120)
        doan = ("…" if dau else "") + goc[dau : dau + 420] + ("…" if len(goc) > dau + 420 else "")
        ra.append({"doan": doan, "vai": d["vai"], "luc": d["luc"][:16].replace("T", " "), "file": d["duong_dan"]})
    return ra


def goi_nho(cau: str, session_id: str) -> str:
    """Dựng phần bộ nhớ liên quan đến câu này. Trong một session, file chưa đổi thì không nạp lại."""
    chu = tach_chu(cau)
    khop = []
    for thu_muc, nhan in (("viec", "Việc"), ("nguoi", "Người"), ("bai-hoc", "Bài học mảng")):
        for p in _cac_file(thu_muc):
            try:
                dau, than = doc_dau(p.read_text(encoding="utf-8"))
            except OSError:
                continue
            cum = dau.get("tu-khoa", []) if thu_muc == "bai-hoc" else _ten_goi(p, dau)
            if any(co_cum(chu, t) for t in ([cum] if isinstance(cum, str) else cum)):
                khop.append((p, nhan, dau, than))

    manh, het = [], TOI_DA
    with kho.mo() as c:
        for p, nhan, dau, than in khop:
            sua = p.stat().st_mtime
            r = c.execute("SELECT sua_luc FROM da_nap WHERE session_id=? AND duong_dan=?", (session_id, str(p))).fetchone()
            if r and r[0] == sua:
                continue
            phu = "; ".join(f"{k}: {', '.join(v) if isinstance(v, list) else v}" for k, v in dau.items() if k != "tu-khoa")
            m = f"### {nhan}: {p.stem} ({p})\n{phu}\n{cat(than.strip(), TOI_DA_MOT_FILE, ', mở file để đọc hết')}"
            if len(m) > het:
                manh.append(f"### {nhan}: {p.stem} có liên quan nhưng chưa nạp vì hết chỗ. Nội dung nằm ở {p}")
                continue
            het -= len(m)
            manh.append(m)
            c.execute("INSERT OR REPLACE INTO da_nap VALUES(?,?,?)", (session_id, str(p), sua))

    if any(co_cum(chu, d) for d in _DAU_HIEU_HOI_CHUYEN_CU):
        cu = tim(cau, 5, bo_session=session_id)
        if cu:
            doan = "\n".join(f"- {k['luc']}, {'chủ nói' if k['vai'] == 'user' else 'Haru nói'}: {k['doan']}\n  (đầy đủ: {k['file']})" for k in cu)
            manh.append(cat(f"### Hội thoại cũ có thể liên quan\n{doan}", max(1500, het)))
    if not manh:
        return ""
    return cat("Bộ nhớ của Haru liên quan đến tin này:\n\n" + "\n\n".join(manh), TOI_DA + 300)


def _doc(ten: str) -> str:
    p = NAO / ten
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def dau_phien(phan: str, ban_giao: str | None = None) -> str:
    """Nội dung nạp lúc mở session, chia nhiều phần để phần nào cũng dưới giới hạn."""
    if phan == "loi":
        return cat(_doc("LOI.md"), TOI_DA, ", LOI.md đang quá dài, cần rút gọn")
    if phan == "ho-so":
        return cat(_doc("ho-so/ve-chu.md"), TOI_DA, ", mở ho-so/ve-chu.md để đọc hết")
    if phan == "bai-hoc":
        return cat(doc_dau(_doc("bai-hoc/loi.md"))[1].strip(), TOI_DA, ", bai-hoc/loi.md đang quá dài")
    if phan == "hien-trang":
        manh = [f"Bây giờ là {bay_gio_chu()}. Kho bộ nhớ: {NAO}"]
        viec = [(p, doc_dau(p.read_text(encoding="utf-8"))[0]) for p in _cac_file("viec")]
        if viec:
            manh.append("Việc đang theo dõi:\n" + "\n".join(
                f"- {d.get('ten', p.stem)}" + (f", hạn {d['han']}" if d.get("han") else "")
                + (f", giao {d['giao-cho']}" if d.get("giao-cho") else "") + (f" [{d['trang-thai']}]" if d.get("trang-thai") else "")
                for p, d in viec[:60]))  # fmt: skip
        nguoi = [doc_dau(p.read_text(encoding="utf-8"))[0].get("ten", p.stem) for p in _cac_file("nguoi")]
        if nguoi:
            manh.append("Người đã có hồ sơ: " + ", ".join(nguoi[:150]))
        mang = [p.stem for p in _cac_file("bai-hoc")]
        if mang:
            manh.append("Bài học theo mảng (thư mục bai-hoc): " + ", ".join(mang))
        if ban_giao and Path(ban_giao).exists():
            manh.append(f"Bàn giao từ session trước ({ban_giao}):\n{Path(ban_giao).read_text(encoding='utf-8').strip()}")
        return cat("\n\n".join(manh), TOI_DA)
    raise ValueError(phan)


def viec_den_han(so_ngay: int = 3) -> list[dict]:
    """Việc quá hạn hoặc đến hạn trong mấy ngày tới, đọc từ phần đầu các file viec/*.md."""
    ra, nay = [], date.today()
    for p in _cac_file("viec"):
        d, _ = doc_dau(p.read_text(encoding="utf-8"))
        m = re.match(r"\d{4}-\d{2}-\d{2}", str(d.get("han", "")))
        if not m or d.get("trang-thai") in ("xong", "huy", "hủy"):
            continue
        han = datetime.strptime(m[0], "%Y-%m-%d").date()
        if han <= nay + timedelta(days=so_ngay):
            ra.append({"ten": d.get("ten", p.stem), "han": han, "con": (han - nay).days, "giao": d.get("giao-cho", ""), "file": str(p)})
    return sorted(ra, key=lambda x: x["han"])


def ghi_nhip() -> Path:
    """Tổng hợp giờ chủ hay nhắn thành file để Haru biết lúc nào nên nhắn, lúc nào nên im."""
    dong = kho.hoi("SELECT thu, gio, COUNT(*) n FROM nhip WHERE luc > strftime('%s','now','-90 days') GROUP BY thu, gio")
    bang = {(d["thu"], d["gio"]): d["n"] for d in dong}
    tong = sum(bang.values())
    ra = [f"# Nhịp nhắn tin của chủ\n\nMáy tự đếm, 90 ngày gần nhất, tổng {tong} tin. Cập nhật {bay_gio_chu()}.\n\n"]
    ra.append("| Thứ | Giờ hay nhắn nhất | Số tin |\n|---|---|---|\n")
    for t in range(7):
        g = sorted(((n, h) for (thu, h), n in bang.items() if thu == t), reverse=True)
        top = ", ".join(f"{h}h ({n})" for n, h in g[:4]) or "chưa có"
        ra.append(f"| {['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'][t]} | {top} | {sum(n for n, _ in g)} |\n")
    if tong < 50:
        ra.append("\nCòn ít dữ liệu, chưa nên kết luận gì.\n")
    p = NAO / "ho-so" / "nhip-nhan-tin.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(ra), encoding="utf-8")
    return p
