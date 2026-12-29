"""Điểm vào cho mọi hook của Claude Code: python hook.py <tên>. Đọc JSON từ stdin, trả JSON ra stdout."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Bộ canh hỏng thì mọi thao tác bị chặn, nên ở đây chỉ nạp đúng thứ bộ canh cần.
# Phần nhớ và lưu trữ thì hook nào dùng mới nạp, để lỗi ở đó không khóa luôn bộ canh.
from haru import canh, duyet  # noqa: E402


def _ra(su_kien: str, **truong) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": su_kien, **truong}}, ensure_ascii=True))


def dau_phien(vao: dict, phan: str) -> None:
    from haru import nho

    nd = nho.dau_phien(phan, os.environ.get("HARU_BAN_GIAO"))
    if nd:
        _ra("SessionStart", additionalContext=nd)


def goi_nho(vao: dict) -> None:
    from haru import nho

    nd = nho.goi_nho(vao.get("prompt") or "", vao.get("session_id") or "")
    if nd:
        _ra("UserPromptSubmit", additionalContext=nd)


def canh_cong_cu(vao: dict) -> None:
    """PreToolUse. Session tự động thì hỏi qua Telegram; đang ngồi trước máy thì để Claude Code hỏi như thường."""
    kq = canh.xet(vao["tool_name"], vao.get("tool_input") or {}, duyet.TU_DONG)
    if not kq:
        return
    kieu, ly_do = kq
    if kieu == "nhac":
        _ra("PreToolUse", additionalContext=f"Luật Haru tự đặt: {ly_do}")
    elif kieu == "cam":
        _ra("PreToolUse", permissionDecision="deny", permissionDecisionReason=f"Luật an toàn của Haru cấm: {ly_do}")
    elif not duyet.TU_DONG:
        _ra("PreToolUse", permissionDecision="ask", permissionDecisionReason=f"Haru cần hỏi trước: {ly_do}")
    else:
        tra = duyet.xin(ly_do, canh.mo_ta(vao["tool_name"], vao.get("tool_input") or {}), vao.get("session_id"))
        _ra(
            "PreToolUse",
            permissionDecision="allow" if tra == "dong_y" else "deny",
            permissionDecisionReason=duyet.LOI_NHAN[tra],
        )


def xin_quyen(vao: dict) -> None:
    """PermissionRequest: thứ Claude Code vốn sẽ hỏi trên màn hình thì chuyển sang hỏi qua Telegram."""
    if not duyet.TU_DONG:
        return
    tra = duyet.xin("Claude Code cần xin phép", canh.mo_ta(vao["tool_name"], vao.get("tool_input") or {}), vao.get("session_id"))
    if tra == "dong_y":
        _ra("PermissionRequest", decision={"behavior": "allow"})
    else:
        _ra("PermissionRequest", decision={"behavior": "deny", "message": duyet.LOI_NHAN[tra]})


def luu_tru(vao: dict) -> None:
    from haru import luutru

    if vao.get("transcript_path"):
        luutru.luu(vao["transcript_path"], vao.get("session_id"))


VIEC = {"dau-phien": dau_phien, "goi-nho": goi_nho, "canh": canh_cong_cu, "xin-quyen": xin_quyen, "luu-tru": luu_tru}

if __name__ == "__main__":
    VIEC[sys.argv[1]](json.loads(sys.stdin.buffer.read().decode("utf-8")), *sys.argv[2:])
