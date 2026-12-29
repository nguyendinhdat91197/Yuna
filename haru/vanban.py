"""Xử lý chữ: so khớp tiếng Việt, đọc phần đầu file .md, đổi định dạng cho Telegram."""

import html
import re
import unicodedata

_CHU = re.compile(r"\w+", re.UNICODE)


def bo_dau(s: str) -> str:
    """'Đặng Hùng' -> 'dang hung'."""
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d").replace("Đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def tach_chu(s: str) -> list[str]:
    return _CHU.findall(unicodedata.normalize("NFC", s))


def _khop_chu(chu: str, mau: str) -> bool:
    """Gõ có dấu thì phải đúng dấu ('Hưng' không khớp 'Hùng'); gõ không dấu thì khớp bỏ dấu."""
    chu, mau = chu.lower(), mau.lower()
    return chu == mau or (chu == bo_dau(chu) and chu == bo_dau(mau))


def co_cum(chu_cau: list[str], cum: str) -> bool:
    """Câu (đã tách chữ) có chứa cụm này không, tính theo từng chữ trọn vẹn."""
    mau = tach_chu(cum)
    n = len(mau)
    if not n:
        return False
    for i in range(len(chu_cau) - n + 1):
        doan = chu_cau[i : i + n]
        if all(_khop_chu(c, m) for c, m in zip(doan, mau)):
            # Tên một chữ rất ngắn ("An", "Hà") dễ trùng chữ thường, nên đòi viết hoa.
            if n == 1 and len(mau[0]) <= 2 and not doan[0][0].isupper():
                continue
            return True
    return False


def doc_dau(noi_dung: str) -> tuple[dict, str]:
    """Đọc phần đầu file dạng '---\\nkhoa: gia tri\\n---'. Giá trị [a, b] thành danh sách."""
    noi_dung = noi_dung.lstrip("\ufeff")
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n?(.*)", noi_dung, re.S)
    if not m:
        return {}, noi_dung
    dau = {}
    for dong in m[1].splitlines():
        if ":" not in dong or dong.lstrip().startswith("#"):
            continue
        k, v = dong.split(":", 1)
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            dau[k.strip()] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            dau[k.strip()] = v.strip("'\"")
    return dau, m[2]


def cat(s: str, toi_da: int, ghi_chu: str = "") -> str:
    if len(s) <= toi_da:
        return s
    duoi = f"\n[... còn {len(s) - toi_da} ký tự{ghi_chu}]"
    return s[: max(0, toi_da - len(duoi))] + duoi


def chia_tin(s: str, toi_da: int = 3500) -> list[str]:
    """Chia tin dài theo đoạn/dòng để vừa giới hạn 4096 ký tự của Telegram."""
    s = s.strip()
    ra = []
    while len(s) > toi_da:
        k = max(s.rfind("\n\n", 0, toi_da), s.rfind("\n", 0, toi_da))
        if k < toi_da // 3:
            k = s.rfind(" ", 0, toi_da)
        if k < toi_da // 3:
            k = toi_da
        ra.append(s[:k].rstrip())
        s = s[k:].lstrip()
    if s:
        ra.append(s)
    return ra


def md_sang_html(s: str) -> str:
    """Đổi Markdown thường gặp sang HTML mà Telegram hiểu. Còn lại giữ nguyên chữ."""
    cat_giu: list[str] = []

    def giu(h: str) -> str:
        cat_giu.append(h)
        return f"\x00{len(cat_giu) - 1}\x00"

    s = s.replace("\x00", "")
    s = re.sub(r"```[\w+-]*\n?(.*?)```", lambda m: giu(f"<pre>{html.escape(m[1].rstrip())}</pre>"), s, flags=re.S)
    s = re.sub(r"`([^`\n]+)`", lambda m: giu(f"<code>{html.escape(m[1])}</code>"), s)
    s = re.sub(
        r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)",
        lambda m: giu(f'<a href="{html.escape(m[2], quote=True)}">{html.escape(m[1])}</a>'),
        s,
    )
    s = html.escape(s, quote=False)
    s = re.sub(r"^#{1,6}\s+(.+)$", r"<b>\1</b>", s, flags=re.M)
    s = re.sub(r"\*\*([^*\n]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"^(\s*)[-*]\s+", r"\1• ", s, flags=re.M)
    return re.sub(r"\x00(\d+)\x00", lambda m: cat_giu[int(m[1])], s)


_BI_MAT = [
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),  # token bot Telegram
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}"),
    re.compile(r"\b1//[A-Za-z0-9_-]{30,}"),  # refresh token Google
    re.compile(r"\bAIza[A-Za-z0-9_-]{35}\b"),
    re.compile(r"\bGOCSPX-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
]
_MAT_KHAU = re.compile(r"((?:mật khẩu|mat khau|password|passwd|mã otp|otp)\s*(?:là|la|is|:|=)\s*)(\S+)", re.I)


def che_bi_mat(s: str) -> str:
    """Che token và mật khẩu trước khi ghi hội thoại lên OneDrive."""
    for r in _BI_MAT:
        s = r.sub("[đã che]", s)
    return _MAT_KHAU.sub(r"\1[đã che]", s)
