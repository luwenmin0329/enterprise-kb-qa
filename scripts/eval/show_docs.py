"""打印指定知识库文档正文（去 frontmatter），供评测集编写核对事实点。"""
import glob
import os
import sys

BASE = "data/raw/confluence"
NAMES = sys.argv[1:]


def main():
    for name in NAMES:
        hits = glob.glob(os.path.join(BASE, "*", name + ".md"))
        if not hits:
            print("### NOT FOUND:", name)
            continue
        text = open(hits[0], encoding="utf-8").read()
        body = text.split("---", 2)[-1].strip() if text.startswith("---") else text
        print("=" * 20, name)
        print("\n".join(body.splitlines()[:38]))
        print()


if __name__ == "__main__":
    main()
