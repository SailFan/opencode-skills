"""
PDF 解析辅助脚本：抽取文本 + 渲染页面为图片（供视觉解析）。

用法:
    python pdf-extract.py <pdf文件路径> [输出目录]

输出:
    <输出目录>/pdf-pages.md     按页拼接的文本
    <输出目录>/page-XX.png      每页渲染图（需要 pymupdf）
    stdout                      页数统计 + 文本过少（需视觉解析）的页码

依赖:
    pip install pypdf pymupdf
"""

import sys
import os
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    print("缺少依赖 pypdf，请先执行: pip install pypdf pymupdf")
    sys.exit(1)


def main():
    if len(sys.argv) < 2:
        print("用法: python pdf-extract.py <pdf文件路径> [输出目录]")
        sys.exit(1)

    pdf_path = Path(sys.argv[1]).resolve()
    if not pdf_path.exists():
        print(f"文件不存在: {pdf_path}")
        sys.exit(1)

    out_dir = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else pdf_path.parent / (pdf_path.stem + "_extract")
    out_dir.mkdir(parents=True, exist_ok=True)

    reader = PdfReader(str(pdf_path))
    page_count = len(reader.pages)
    md_lines = [f"# {pdf_path.name}\n\n共 {page_count} 页\n"]

    sparse_pages = []
    for i, page in enumerate(reader.pages, start=1):
        try:
            text = (page.extract_text() or "").strip()
        except Exception as e:
            text = ""
            print(f"第 {i} 页文本抽取失败: {e}")

        md_lines.append(f"\n## 第 {i} 页\n\n{text if text else '（无文本层，需视觉解析）'}\n")
        if len(text) < 20:
            sparse_pages.append(i)

    md_path = out_dir / "pdf-pages.md"
    md_path.write_text("".join(md_lines), encoding="utf-8")
    print(f"文本已输出: {md_path}")

    rendered = []
    try:
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz  # 旧版 pymupdf
        doc = fitz.open(str(pdf_path))
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            img_path = out_dir / f"page-{i:02d}.png"
            pix.save(str(img_path))
            rendered.append(img_path)
        doc.close()
        print(f"页面图片已输出: {len(rendered)} 张 → {out_dir}")
    except ImportError:
        print("未安装 pymupdf，无法渲染页面图片。需要视觉解析时请先执行: pip install pymupdf")
    except Exception as e:
        print(f"页面渲染失败: {e}")

    print(f"总页数: {page_count}")
    if sparse_pages:
        print(f"文本过少、必须看图的页: {', '.join(map(str, sparse_pages))}")
    else:
        print("所有页面均有文本层；含流程图/截图的页仍需看渲染图确认")


if __name__ == "__main__":
    main()
