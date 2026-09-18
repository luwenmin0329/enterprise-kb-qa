# -*- coding: utf-8 -*-
"""临时：对比 Windows 副本与 WSL 的差异"""
import os
import subprocess

W = "/mnt/c/Users/wangy/Desktop/pp"
BASE = "/home/wyc/workdir/5-KnowAnswer/enterprise-kb-qa"

pairs = [
    ("frontend/consumer/src", "frontend/consumer/src"),
    ("frontend/employee/src", "frontend/employee/src"),
    ("docs", "docs"),
    ("src/api", "src/api"),
    ("tests", "tests"),
    ("src", "src"),
]

for wp, lp in pairs:
    r = subprocess.run(
        ["diff", "-rq", os.path.join(W, wp), os.path.join(BASE, lp)],
        capture_output=True, text=True)
    lines = [x for x in (r.stdout + r.stderr).splitlines() if x.strip()]
    print(f"### {wp} vs {lp}: {len(lines)} 处差异")
    for x in lines[:15]:
        print("  ", x[:200])
