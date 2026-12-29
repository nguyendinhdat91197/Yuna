"""Lưu mọi hội thoại của Haru thành file .md trong kho nhớ và lập chỉ mục để tra lại.

Chỉ lưu hội thoại của Haru. Dự án Claude Code khác trên máy thì không đọc, không chép.
"""

import json
import re
import time
from datetime import datetime
from pathlib import Path

from . import kho
from .cauhinh import GOC, NAO, vao_thung_rac
from .vanban import bo_dau, che_bi_mat

_NHAC_HE_THONG = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
THU_MUC_CLAUDE = Path.home() / ".claude" / "projects"


def ten_du_an(duong_dan: Path | str) -> str:
    """Claude Code đặt tên thư mục hội thoại theo đường dẫn dự án, chữ nào ngoài a-z, 0-9 thì thành dấu gạch."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(duong_dan))


DU_AN_HARU = ten_du_an(GOC)


def _tom_tat_cong_cu(b: dict) -> str:
    vao = b.get("input") or {}
    for k in ("description", "command", "file_path", "pattern", "query", "url", "prompt"):
        if vao.get(k):
            return f"[dùng {b.get('name')}: {str(vao[k]).splitlines()[0][:160]}]"
    return f"[dùng {b.get('name')}]"


def doc_hoi_thoai(duong_dan: Path) -> list[dict]:
    """Rút lời hai bên từ file .jsonl của Claude Code. Bỏ kết quả công cụ và phần hệ thống chèn vào."""
    ra = []
    with open(duong_dan, encoding="utf-8", errors="replace") as f:
        for dong in f:
            try:
                d = json.loads(dong)
            except json.JSONDecodeError:
                continue  # dòng cuối có thể đang ghi dở
            if d.get("type") not in ("user", "assistant") or d.get("isSidechain") or d.get("isMeta"):
                continue
            nd = (d.get("message") or {}).get("content")
            khoi = [{"type": "text", "text": nd}] if isinstance(nd, str) else (nd or [])
            chu, cong_cu = [], []
            for b in khoi:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text":
                    t = _NHAC_HE_THONG.sub("", b.get("text") or "").strip()
                    if t:
                        chu.append(t)
                elif b.get("type") == "tool_use":
                    cong_cu.append(_tom_tat_cong_cu(b))
            if not chu and not cong_cu:
                continue
            try:
                luc = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00")).astimezone()
            except (KeyError, ValueError):
                luc = datetime.now().astimezone()
            ra.append(
                {
                    "vai": "user" if d["type"] == "user" else "haru",
                    "chu": che_bi_mat("\n\n".join(chu)),
                    "cong_cu": che_bi_mat("\n".join(cong_cu)),
                    "luc": luc,
                }
            )
    return ra


def luu(duong_dan: str | Path, session_id: str | None = None, bat_buoc: bool = False) -> Path | None:
    """Ghi một hội thoại ra .md và cập nhật chỉ mục. Không đổi, hoặc không phải của Haru, thì bỏ qua."""
    p = Path(duong_dan)
    if p.parent.name != DU_AN_HARU or not p.exists():
        return None
    sid = session_id or p.stem
    kich_thuoc = p.stat().st_size
    cu = kho.hoi("SELECT * FROM luu_tru WHERE session_id=?", sid)
    if cu and cu[0]["kich_thuoc"] == kich_thuoc and not bat_buoc and Path(cu[0]["duong_dan"]).exists():
        return Path(cu[0]["duong_dan"])
    tin = doc_hoi_thoai(p)
    loi_nguoi = [t for t in tin if t["vai"] == "user" and t["chu"]]
    if not loi_nguoi:
        return None

    bd = tin[0]["luc"]
    dich = Path(cu[0]["duong_dan"]) if cu else NAO / "hoi-thoai" / f"{bd:%Y-%m}" / f"{bd:%Y-%m-%d_%H%M}_{sid[:8]}.md"
    tieu_de = " ".join(loi_nguoi[0]["chu"].split())[:90]
    dong = [f"---\nsession: {sid}\nbat-dau: {bd:%Y-%m-%d %H:%M}\nnguon: {p.parent.name}\n---\n\n# {tieu_de}\n"]
    truoc = None
    for t in tin:
        if t["chu"]:
            dong.append(f"\n## {'Chủ' if t['vai'] == 'user' else 'Haru'} · {t['luc']:%d/%m %H:%M}\n\n{t['chu']}\n")
            truoc = t["vai"]
        if t["cong_cu"]:
            if truoc != "haru":
                dong.append(f"\n## Haru · {t['luc']:%d/%m %H:%M}\n")
                truoc = "haru"
            dong.append(f"\n{t['cong_cu']}\n")
    dich.parent.mkdir(parents=True, exist_ok=True)
    dich.write_text("".join(dong), encoding="utf-8")

    with kho.mo() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM tim WHERE session_id=?", (sid,))
        c.executemany(
            "INSERT INTO tim VALUES(?,?,?,?,?)",
            [(bo_dau(t["chu"]), t["chu"], t["vai"], t["luc"].isoformat(), sid) for t in tin if t["chu"]],
        )
        c.execute("INSERT OR REPLACE INTO luu_tru VALUES(?,?,?,?)", (sid, str(dich), kich_thuoc, time.time()))
        c.execute("COMMIT")
    return dich


def luu_tat_ca() -> int:
    """Lưu những hội thoại của Haru chưa kịp lưu. Trả về số file đã xử lý."""
    n = 0
    for p in (THU_MUC_CLAUDE / DU_AN_HARU).glob("*.jsonl"):
        try:
            n += luu(p) is not None
        except OSError as e:
            print(f"Bỏ qua {p.name}: {e}")
    return n


def quen(session_id: str) -> list[Path]:
    """Bỏ một hội thoại khỏi kho: file .md vào thùng rác, gỡ khỏi chỉ mục tra cứu.

    Hội thoại của Haru thì bỏ cả bản gốc, không thì đêm sau lại bị lưu. Bản gốc của dự án khác thì không đụng tới.
    """
    r = kho.hoi("SELECT duong_dan FROM luu_tru WHERE session_id=?", session_id)
    ds = [Path(r[0][0])] if r else []
    ds.append(THU_MUC_CLAUDE / DU_AN_HARU / f"{session_id}.jsonl")
    da_bo = [vao_thung_rac(p) for p in ds if p.exists()]
    with kho.mo() as c:
        for bang in ("tim", "luu_tru", "tin_session"):
            c.execute(f"DELETE FROM {bang} WHERE session_id=?", (session_id,))
    return da_bo
