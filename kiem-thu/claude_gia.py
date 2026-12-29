"""Claude giả để kiểm thử: nhận cùng tham số, in cùng kiểu stream-json, ghi transcript giống thật."""

import json
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

ts = sys.argv[1:]
de_bai = sys.stdin.read()
tiep = ts[ts.index("--resume") + 1] if "--resume" in ts else None
kho = Path(os.environ["HARU_THU_TRANSCRIPT"])
kho.mkdir(parents=True, exist_ok=True)


def ra(**d):
    print(json.dumps(d, ensure_ascii=False), flush=True)


if tiep and not (kho / f"{tiep}.jsonl").exists():
    ra(type="result", subtype="error_during_execution", is_error=True, session_id=tiep, errors=[f"No conversation found with session ID: {tiep}"])
    sys.exit(1)

sid = tiep or str(uuid.uuid4())
ra(type="system", subtype="init", session_id=sid)
token = 200_000 if "HET CHO" in de_bai else 5_000
if m := re.search(r"NGU (\d+)", de_bai):
    time.sleep(int(m[1]))
if m := re.search(r"Ghi file bàn giao (.+?\.md)", de_bai):
    Path(m[1]).write_text("bàn giao: đang làm báo cáo quý 4", encoding="utf-8")
tra_loi = f"loai={os.environ.get('HARU_LOAI')} tiep={bool(tiep)} bangiao={bool(os.environ.get('HARU_BAN_GIAO'))} | {de_bai[-300:]}"
ra(type="assistant", session_id=sid, message={"content": [{"type": "text", "text": tra_loi}], "usage": {"input_tokens": token, "output_tokens": 10}})
with open(kho / f"{sid}.jsonl", "a", encoding="utf-8") as f:
    for vai, nd in (("user", de_bai), ("assistant", tra_loi)):
        d = {"type": vai, "sessionId": sid, "timestamp": datetime.now(timezone.utc).isoformat(), "message": {"role": vai, "content": nd}}
        f.write(json.dumps(d, ensure_ascii=False) + "\n")
if "BAO LOI" in de_bai:
    ra(type="result", subtype="success", is_error=True, session_id=sid, result="You've hit your limit")
else:
    ra(type="result", subtype="success", is_error=False, session_id=sid, result=tra_loi, total_cost_usd=0.01)
