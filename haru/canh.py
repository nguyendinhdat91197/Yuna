"""Bộ canh: thao tác nào được làm luôn, thao tác nào phải hỏi chủ, thao tác nào cấm hẳn.

Đây là lớp thứ hai, chạy trước bộ phân loại của chế độ auto trong Claude Code. So khớp chuỗi không thể
bắt được mọi cách lách, nên các lệnh gửi ra ngoài (mail...) còn tự xin duyệt ngay trong code gửi.
"""

import re
import time
import tomllib
from pathlib import Path

from . import kho
from .cauhinh import GOC, NAO

FILE_LUAT = "luat-chan.toml"
CONG_CU_SHELL = ("Bash", "PowerShell", "Monitor")
CONG_CU_FILE = ("Write", "Edit", "NotebookEdit")

_VI_TRI_LENH = r"(?:^|[;&|({\n`]|/c\s+[\"']?|\b(?:sudo|xargs|then|do)\s)\s*"
_HOI = [
    (_VI_TRI_LENH + r"(?:rm|rmdir|rd|del|erase|ri|unlink|shred)(?:\.exe)?\s", "xóa file"),
    (r"\bRemove-Item\b|\bClear-Content\b|\bClear-RecycleBin\b|\bfind\b.*\s-delete\b|\brobocopy\b.*/(?:mir|purge)\b", "xóa file"),
    (r"\bshutil\.rmtree|\bos\.(?:remove|unlink|rmdir|removedirs)\b|\.unlink\(|::Delete\(|\.Delete\(", "xóa file bằng code"),
    (r"\b(?:DROP\s+(?:TABLE|DATABASE|SCHEMA)|TRUNCATE\s+TABLE|DELETE\s+FROM)\b", "xóa dữ liệu trong database"),
    (r"\bgit\s+(?:clean\b|reset\s+--hard|push\b.*(?:--force|\s-f\b)|branch\s+-D|checkout\s+--\s|restore\s)", "thao tác git mất dữ liệu"),
    (_VI_TRI_LENH + r"(?:format(?:\.com)?\s+[a-z]:|diskpart|cipher\s+/w)", "đụng đến ổ đĩa"),
    (r"\b(?:curl|wget)\b.*(?:\s-d\b|--data|--form|\s-F\s|--json|--upload-file|\s-T\s|(?:-X|--request)[\s=]*[\"']?(?:POST|PUT|PATCH|DELETE))", "gửi dữ liệu ra ngoài"),
    (r"\b(?:Invoke-RestMethod|Invoke-WebRequest|irm|iwr)\b.*-Method\s+[\"']?(?:Post|Put|Patch|Delete)", "gửi dữ liệu ra ngoài"),
    (r"\bSend-MailMessage\b|\bsmtplib\b", "gửi mail"),
    (r"\bschtasks\b.*/(?:create|delete|change)|\b(?:Register|Unregister|Set)-ScheduledTask\b|\breg(?:\.exe)?\s+(?:add|delete)\b|\b(?:Set|New|Remove)-ItemProperty\b", "đổi cấu hình Windows"),
    (r"\bnetsh\b|\bSet-MpPreference\b|\bSet-ExecutionPolicy\b|\bpowercfg\b.*/(?:change|set|x)\b|\bNew-NetFirewallRule\b|\bnet\s+user\b", "đổi cấu hình hệ thống"),
    (r"\b(?:shutdown|Stop-Computer|Restart-Computer)\b", "tắt hoặc khởi động lại máy"),
    (r"\s-(?:e|ec|enc|encodedcommand)\s+[A-Za-z0-9+/=]{20,}", "lệnh bị mã hóa, không đọc được"),
    (r"\b(?:Invoke-Expression|iex)\b.*\b(?:irm|iwr|DownloadString|Invoke-WebRequest|Invoke-RestMethod)\b|\b(?:irm|iwr|curl|wget)\b.*\|\s*(?:iex|Invoke-Expression|bash|sh|python)\b", "tải mã từ mạng về chạy thẳng"),
]  # fmt: skip
HOI = [(re.compile(r, re.I | re.S), ly) for r, ly in _HOI]
CAM = re.compile(r"bi-mat\.bin|token-telegram\.txt|\.credentials\.json|Crypt(?:Unp|P)rotectData|\bbimat\b|\bhanh_dong\b|\bdong_y\b", re.I)
MCP_HOI = re.compile(
    r"(?:^|_)(?:delete|trash|remove|clear|send|reply|forward|share|publish|post|schedule|pay|payment|refund|"
    r"charge|transfer|payout|purchase|order|invoice|submit|respond)(?:_|$)"
)
_FILE_LOI = re.compile(
    r"(?:hook|canh|duyet|hooks|bimat|cau|phien|google|kho|cauhinh)\.py|settings(?:\.local)?\.json|cau-hinh\.toml", re.I
)
_LENH_GHI = re.compile(r">|\b(?:Set-Content|Add-Content|Out-File|Copy-Item|Move-Item|Rename-Item|New-Item|tee|cp|mv|sed\s+-i|write_text|write_bytes|open\()", re.I)


def _trong(p: Path, cha: Path) -> bool:
    try:
        return p.resolve().is_relative_to(cha.resolve())
    except OSError:
        return False


def _luat_rieng() -> list[dict]:
    """Luật Haru tự viết thêm sau khi mắc lỗi. Chỉ siết thêm được, không nới được."""
    p = NAO / FILE_LUAT
    if not p.exists():
        return []
    try:
        ds = tomllib.loads(p.read_text(encoding="utf-8")).get("luat", [])
        for lu in ds:
            lu["_mau"] = re.compile(lu["mau"], re.I | re.S)
        return ds
    except (tomllib.TOMLDecodeError, re.error, KeyError, TypeError, OSError) as e:
        # File luật hỏng thì bỏ qua phần này và báo chủ, không để kẹt mọi thao tác.
        if time.time() - float(kho.meta("bao_luat_hong", "0")) > 86400:
            kho.dat_meta("bao_luat_hong", time.time())
            kho.gui(f"⚠️ File {FILE_LUAT} bị hỏng nên các luật tự viết đang không chạy: {e}", chu_dong=True)
        return []


def xet(cong_cu: str, vao: dict, tu_dong: bool) -> tuple[str, str] | None:
    """Trả về ('cam'|'hoi'|'nhac', lý do), hoặc None nếu không có gì phải chặn.

    tu_dong = session do Haru mở, không có ai ngồi trước màn hình.
    """
    if cong_cu in CONG_CU_SHELL:
        lenh = str(vao.get("command") or "")
        if CAM.search(lenh):
            return "cam", "đụng đến nơi cất token hoặc tự duyệt thay chủ"
        for mau, ly_do in HOI:
            if mau.search(lenh):
                return "hoi", ly_do
        if tu_dong and _FILE_LOI.search(lenh) and _LENH_GHI.search(lenh):
            return "hoi", "sửa phần lõi của chính Haru"
        chuoi = lenh
    elif cong_cu in CONG_CU_FILE:
        duong = str(vao.get("file_path") or vao.get("notebook_path") or "")
        p = Path(duong)
        if CAM.search(p.name):
            return "cam", "đụng đến nơi cất token và mật khẩu"
        if tu_dong and (
            _trong(p, GOC / "haru") or _trong(p, GOC / ".claude") or p.name.lower() in ("cau-hinh.toml", "hook.py")
            or p.name.lower() in ("settings.json", "settings.local.json")
        ):  # fmt: skip
            return "hoi", "sửa phần lõi của chính Haru"
        chuoi = duong + "\n" + str(vao.get("content") or vao.get("new_string") or vao.get("new_source") or "")
    elif cong_cu.startswith("mcp__"):
        if MCP_HOI.search(cong_cu.rsplit("__", 1)[-1].lower()):
            return "hoi", "gửi đi, xóa hoặc thanh toán qua kết nối ngoài"
        chuoi = str(vao)
    else:
        return None

    for lu in _luat_rieng():
        ap = lu.get("cong-cu", [])
        if (not ap or cong_cu in ap) and lu["_mau"].search(chuoi):
            kieu = {"chan": "cam", "hoi": "hoi", "nhac": "nhac"}.get(lu.get("kieu", "chan"), "cam")
            return kieu, lu.get("loi-nhan", "vi phạm luật tự viết")
    return None


def mo_ta(cong_cu: str, vao: dict) -> str:
    """Mô tả đúng thao tác sắp làm để chủ đọc trước khi bấm duyệt."""
    if cong_cu in CONG_CU_SHELL:
        return f"{vao.get('description') or ''}\n\n{vao.get('command') or ''}".strip()
    if cong_cu == "Edit":
        return f"{vao.get('file_path')}\n\n--- bỏ\n{vao.get('old_string')}\n\n+++ thay bằng\n{vao.get('new_string')}"
    if cong_cu == "Write":
        return f"{vao.get('file_path')}\n\n{vao.get('content')}"
    return cong_cu.replace("mcp__", "").replace("__", " / ") + "\n\n" + "\n".join(f"{k}: {v}" for k, v in vao.items())
