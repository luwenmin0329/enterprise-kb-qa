"""导出知识库文档清单（doc_id / 标题 / 端点 / 角色 / 版本 / 切片数），供评测集编写时对照。"""
import json
from collections import Counter, OrderedDict

META = "data/vector_store/faiss_index/metadata.json"


def main():
    ms = json.load(open(META, encoding="utf-8"))["metadatas"]
    docs = OrderedDict()
    for m in ms:
        d = docs.setdefault(m["doc_id"], {
            "doc_id": m["doc_id"], "title": m["content"].split("\n")[0].lstrip("# ").strip(),
            "source": m["source"], "endpoint": m["endpoint"],
            "allowed_roles": m["allowed_roles"], "version": m["version"], "chunks": 0,
        })
        d["chunks"] += 1
    rows = sorted(docs.values(), key=lambda x: x["doc_id"])
    json.dump(rows, open("data/eval/doc_index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    lines = ["%s\t%s\t%s\t%s\t%s\t%d" % (
        r["doc_id"], r["endpoint"], "/".join(r["allowed_roles"]), r["version"],
        r["source"].replace("confluence://", ""), r["chunks"]) + "\t" + r["title"] for r in rows]
    open("data/eval/doc_index.tsv", "w", encoding="utf-8").write("\n".join(lines))
    print("docs=%d chunks=%d endpoints=%s" % (
        len(rows), len(ms), dict(Counter(r["endpoint"] for r in rows))))


if __name__ == "__main__":
    main()
