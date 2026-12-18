"""
把 .xmind 导出为缩进文本，便于 case-review 阅读用例结构。

用法:
    python xmind-dump.py <xmind文件路径>
"""

import json
import sys
import zipfile
from pathlib import Path


def dump(node, depth=0):
    title = node.get("title", "")
    labels = node.get("labels")
    suffix = f"  [{','.join(labels)}]" if labels else ""
    print("  " * depth + title.replace("\n", " / ") + suffix)
    for child in node.get("children", {}).get("attached", []):
        dump(child, depth + 1)


def main():
    if len(sys.argv) < 2:
        print("用法: python xmind-dump.py <xmind文件路径>")
        sys.exit(1)

    path = Path(sys.argv[1]).resolve()
    if not path.exists():
        print(f"文件不存在: {path}")
        sys.exit(1)

    with zipfile.ZipFile(path) as zf:
        sheets = json.loads(zf.read("content.json").decode("utf-8"))

    for i, sheet in enumerate(sheets):
        if i > 0:
            print("\n" + "=" * 40 + "\n")
        dump(sheet.get("rootTopic", {}))


if __name__ == "__main__":
    main()
