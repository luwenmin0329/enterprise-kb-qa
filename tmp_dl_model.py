# -*- coding: utf-8 -*-
"""临时：从 hf-mirror 下载 BAAI/bge-large-zh-v1.5 到本地"""
import os
import sys

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "0")

from huggingface_hub import snapshot_download

target = "model_cache/bge-large-zh-v1.5"
print("下载 BAAI/bge-large-zh-v1.5 ->", target)
p = snapshot_download(
    repo_id="BAAI/bge-large-zh-v1.5",
    local_dir=target,
    endpoint="https://hf-mirror.com",
)
print("下载完成:", p)
# 列出文件确认
for root, dirs, files in os.walk(target):
    for f in files:
        fp = os.path.join(root, f)
        print("  ", fp, os.path.getsize(fp))
