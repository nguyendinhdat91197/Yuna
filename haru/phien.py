"""Mở một session Claude Code chạy ngầm và đợi kết quả."""

import json
import os
import subprocess
import sys
import threading
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from .cauhinh import GOC, NAO, lay, tim_claude
from .luutru import _tom_tat_cong_cu

_AN_CUA_SO = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass
class KetQua:
    loi: bool
    noi_dung: str
    session_id: str | None = None
    token: int = 0
    chi_phi: float = 0.0
    het_gio: bool = False


def moi_truong(viec_id: int, loai: str, ban_giao: str | None = None) -> dict:
    # Bỏ các biến của session Claude Code cha (nếu có), không thì session con hiểu nhầm hoàn cảnh.
    e = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE") or k == "CLAUDE_CONFIG_DIR"}
    e.update(DISABLE_AUTO_COMPACT="1", PYTHONUTF8="1", HARU_VIEC=str(viec_id), HARU_LOAI=loai)
    e.pop("HARU_BAN_GIAO", None)
    if ban_giao:
        e["HARU_BAN_GIAO"] = ban_giao
    e["PATH"] = os.pathsep.join([str(GOC), str(Path(sys.executable).parent), e.get("PATH", "")])
    return e


def giet(pid: int) -> None:
    """Dừng session kèm các tiến trình con của nó."""
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=_AN_CUA_SO)


def chay(
    de_bai: str, *, viec_id: int, loai: str, tiep: str | None = None, thu_muc: str | None = None,
    model: str | None = None, ban_giao: str | None = None, phut: float = 60, bao=lambda **k: None,
) -> KetQua:  # fmt: skip
    """Chạy một lượt. `tiep` là session_id cần nói tiếp; `bao` nhận pid, session_id, tien_do khi có."""
    exe = tim_claude()
    if not exe:
        return KetQua(True, "Không tìm thấy Claude Code trên máy. Cài bằng: winget install Anthropic.ClaudeCode")
    lenh = [exe] if not exe.endswith(".py") else [sys.executable, "-X", "utf8", exe]
    lenh += ["-p", "--output-format", "stream-json", "--verbose", "--permission-mode", lay("phien", "che-do", "auto")]
    if not lay("phien", "mcp", False):
        lenh += ["--strict-mcp-config"]
    if tiep:
        lenh += ["--resume", tiep]
    if model or lay("phien", "model"):
        lenh += ["--model", model or lay("phien", "model")]
    lenh += ["--add-dir", str(NAO)] + ([str(thu_muc)] if thu_muc else [])

    p = subprocess.Popen(
        lenh, cwd=GOC, env=moi_truong(viec_id, loai, ban_giao), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, encoding="utf-8", errors="replace", creationflags=_AN_CUA_SO,
    )  # fmt: skip
    bao(pid=p.pid)
    qua_gio = threading.Event()

    def het_gio():
        qua_gio.set()
        giet(p.pid)

    dong_ho = threading.Timer(phut * 60, het_gio)
    dong_ho.daemon = True
    dong_ho.start()
    loi_ra: deque[str] = deque(maxlen=30)
    doc_loi = threading.Thread(target=lambda: loi_ra.extend(p.stderr), daemon=True)
    doc_loi.start()

    sid, token, cuoi = tiep, 0, None
    try:
        try:
            p.stdin.write(de_bai)
            p.stdin.close()
        except OSError:
            pass  # claude thoát sớm; lý do nằm ở stderr
        for dong in p.stdout:
            try:
                d = json.loads(dong)
            except json.JSONDecodeError:
                continue
            if d.get("session_id") and d["session_id"] != sid:
                sid = d["session_id"]
                bao(session_id=sid)
            if d.get("type") == "assistant" and not d.get("parent_tool_use_id"):
                m = d.get("message") or {}
                u = m.get("usage") or {}
                token = sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")) or token  # fmt: skip
                for b in m.get("content") or []:
                    if b.get("type") == "tool_use":
                        bao(tien_do=_tom_tat_cong_cu(b))
            elif d.get("type") == "result":
                cuoi = d
        p.wait()
    finally:
        dong_ho.cancel()
        p.stdout.close()
    doc_loi.join(2)
    p.stderr.close()

    if qua_gio.is_set():
        return KetQua(True, f"Quá {phut:g} phút chưa xong nên mình dừng lại.", sid, token, het_gio=True)
    if not cuoi:
        return KetQua(True, "Session dừng bất thường.\n" + "".join(loi_ra)[-1200:].strip(), sid, token)
    nd = cuoi.get("result") or "\n".join(map(str, cuoi.get("errors") or [])) or f"({cuoi.get('subtype')})"
    loi = bool(cuoi.get("is_error")) or cuoi.get("subtype", "success") != "success"
    return KetQua(loi, nd, sid, token, cuoi.get("total_cost_usd") or 0.0)
