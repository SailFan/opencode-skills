"""
因果链测试用例 YAML → XMind 思维导图

结构：
    root(meta.requirement)
    └── [分组]
        └── N、测试点标题 (labels: priority/tags)
            ├── 前置：xxx            (可选)
            ├── 预期：xxx            (初始态/纯观察步)
            ├── 操作：xxx
            │   ├── 预期：xxx
            │   └── 操作：下一步
            │       └── 预期：xxx
            └── 备注                  (可选，无前缀)

用法:
    python yaml-to-xmind.py <yaml文件路径> [输出目录]

依赖:
    pip install -r requirements.txt
"""

import json
import sys
import uuid
import zipfile
from pathlib import Path

import yaml

MODULE_COLORS = [
    {"fill": "#FFF0B833", "border": "#FFF0B8", "line": "#FFF0B8"},  # 浅黄
    {"fill": "#CBFFB833", "border": "#CBFFB8", "line": "#CBFFB8"},  # 浅绿
    {"fill": "#DB8FFF33", "border": "#DB8FFF", "line": "#DB8FFF"},  # 浅紫
    {"fill": "#8ABEFF33", "border": "#8ABEFF", "line": "#8ABEFF"},  # 浅蓝
]

TAG_LABEL_MAP = {
    "uat": "验收",
    "core": "核心",
    "smoke": "冒烟",
    "security": "安全",
    "regression": "回归",
}


def uid():
    return str(uuid.uuid4())


def node_style(color_set, is_module=False):
    return {
        "id": uid(),
        "properties": {
            "svg:fill": color_set["border"] if is_module else color_set["fill"],
            "fill-pattern": "solid",
            "border-line-width": "0pt",
            "line-color": color_set["line"],
            "line-width": "2pt",
            "fo:font-size": "18pt" if is_module else "14pt",
            "fo:font-weight": "bold" if is_module else "400",
            "fo:color": "#000000" if is_module else "#FFFFFF",
        },
    }


def to_tag_label(tag):
    if not tag:
        return None
    text = str(tag).strip()
    return TAG_LABEL_MAP.get(text.lower(), text)


def fmt_pre(pre):
    if isinstance(pre, list):
        return "；".join(str(p).strip() for p in pre if str(p).strip())
    return str(pre).strip()


def expect_title(expect):
    if isinstance(expect, list):
        lines = [f"{i + 1}、{str(t).strip()}" for i, t in enumerate(expect)]
        return "预期：\n" + "\n".join(lines)
    return f"预期：{str(expect).strip()}"


def validate(doc):
    errors = []
    lists = []

    groups = doc.get("groups")
    cases = doc.get("cases")

    if isinstance(groups, list) and groups:
        for gi, g in enumerate(groups):
            if not g or not g.get("name"):
                errors.append(f"groups[{gi}] 缺少 name")
            if not g or not isinstance(g.get("cases"), list) or not g.get("cases"):
                errors.append(f"groups[{gi}] 缺少 cases")
                continue
            lists.append((f"分组「{g['name']}」", g["cases"]))
    elif isinstance(cases, list) and cases:
        lists.append(("cases", cases))
    else:
        errors.append("未找到 cases 或 groups")

    for scope, case_list in lists:
        for ci, c in enumerate(case_list):
            title = c.get("title") if isinstance(c, dict) else None
            tag = f"{scope} 第{ci + 1}条" + (f"「{title}」" if title else "")
            if not isinstance(c, dict) or not title:
                errors.append(f"{tag}: 缺少 title")
                continue
            steps = c.get("steps")
            if not isinstance(steps, list) or not steps:
                errors.append(f"{tag}: steps 不能为空")
                continue

            seen_action = False
            for si, s in enumerate(steps):
                stag = f"{tag} steps[{si}]"
                if not isinstance(s, dict):
                    errors.append(f"{stag}: 必须是对象")
                    continue
                action = s.get("action")
                has_action = isinstance(action, str) and action.strip() != ""
                has_expect = s.get("expect") is not None

                if not has_action and not has_expect:
                    errors.append(f"{stag}: 缺少 action 或 expect")
                    continue
                if has_action:
                    seen_action = True
                elif seen_action:
                    errors.append(f"{stag}: 纯 expect 步骤只能出现在 steps 开头")

                if has_expect:
                    expect = s.get("expect")
                    if isinstance(expect, list):
                        if not expect:
                            errors.append(f"{stag}: expect 数组不能为空")
                        elif any(x is None or str(x).strip() == "" for x in expect):
                            errors.append(f"{stag}: expect 数组包含空项")
                    elif str(expect).strip() == "":
                        errors.append(f"{stag}: expect 不能为空字符串")

                if has_action and not has_expect and si == len(steps) - 1:
                    errors.append(f"{stag}: 最后一步的 action 缺少 expect（纯构造步骤后必须还有下一步）")

    return errors


def make_node(title, color_set, labels=None):
    node = {"id": uid(), "title": title, "style": node_style(color_set)}
    if labels:
        node["labels"] = labels
    return node


def build_action_node(step, next_node, color_set):
    node = make_node(f"操作：{str(step['action']).strip()}", color_set)
    children = []
    if step.get("expect") is not None:
        children.append(make_node(expect_title(step["expect"]), color_set))
    if step.get("note"):
        children.append(make_node(str(step["note"]).strip(), color_set))
    if next_node:
        children.append(next_node)
    if children:
        node["children"] = {"attached": children}
    return node


def build_chain_nodes(steps, color_set):
    top = []
    i = 0

    # 开头的纯 expect 步骤 → 测试点的直接子节点
    while i < len(steps) and not steps[i].get("action"):
        s = steps[i]
        node = make_node(expect_title(s["expect"]), color_set)
        if s.get("note"):
            node["children"] = {"attached": [make_node(str(s["note"]).strip(), color_set)]}
        top.append(node)
        i += 1

    # 其余步骤：从后往前串成链
    chain = None
    for j in range(len(steps) - 1, i - 1, -1):
        chain = build_action_node(steps[j], chain, color_set)
    if chain:
        top.append(chain)
    return top


def build_case_node(case, num, color_set):
    labels = []
    if case.get("priority"):
        labels.append(str(case["priority"]))
    if isinstance(case.get("tags"), list):
        for tag in case["tags"]:
            label = to_tag_label(tag)
            if label:
                labels.append(label)

    children = []
    if case.get("pre"):
        pre_text = fmt_pre(case["pre"])
        if pre_text:
            children.append(make_node(f"前置：{pre_text}", color_set))
    children.extend(build_chain_nodes(case["steps"], color_set))
    if case.get("note"):
        children.append(make_node(str(case["note"]).strip(), color_set))

    node = make_node(f"{num}、{str(case['title']).strip()}", color_set, labels)
    if children:
        node["children"] = {"attached": children}
    return node


def get_theme():
    return {
        "map": {
            "id": uid(),
            "properties": {
                "svg:fill": "#2C2D30",
                "multi-line-colors": "#FFF0B8 #CBFFB8 #DB8FFF #8ABEFF",
                "color-list": "#2C2D30 #E2DFD4 #D7E3D4 #CBBCD2 #B9C3D0",
                "line-tapered": "none",
            },
        },
        "centralTopic": {
            "id": uid(),
            "properties": {
                "fo:font-family": "Montserrat",
                "fo:font-size": "24pt",
                "fo:font-weight": "500",
                "fo:font-style": "normal",
                "fo:color": "#FFFFFF",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "center",
                "svg:fill": "#2D3654",
                "fill-pattern": "solid",
                "line-width": "2pt",
                "line-color": "#4A6FA5",
                "line-pattern": "solid",
                "border-line-color": "#4A6FA5",
                "border-line-width": "0pt",
                "border-line-pattern": "solid",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
                "arrow-end-class": "org.xmind.arrowShape.none",
                "alignment-by-level": "actived",
            },
        },
        "mainTopic": {
            "id": uid(),
            "properties": {
                "fo:font-family": "Montserrat",
                "fo:font-size": "18pt",
                "fo:font-weight": "400",
                "fo:font-style": "normal",
                "fo:color": "inherited",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "left",
                "svg:fill": "inherited",
                "fill-pattern": "solid",
                "line-width": "2pt",
                "line-color": "inherited",
                "line-pattern": "solid",
                "border-line-color": "inherited",
                "border-line-width": "0pt",
                "border-line-pattern": "solid",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
                "arrow-end-class": "inherited",
            },
        },
        "subTopic": {
            "id": uid(),
            "properties": {
                "fo:font-family": "Montserrat",
                "fo:font-size": "14pt",
                "fo:font-weight": "400",
                "fo:font-style": "normal",
                "fo:color": "inherited",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "left",
                "svg:fill": "inherited",
                "fill-pattern": "solid",
                "line-width": "2pt",
                "line-color": "inherited",
                "line-pattern": "solid",
                "border-line-color": "inherited",
                "border-line-width": "0pt",
                "border-line-pattern": "solid",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
                "arrow-end-class": "inherited",
            },
        },
        "floatingTopic": {
            "id": uid(),
            "properties": {
                "fo:font-family": "Montserrat",
                "fo:font-size": "14pt",
                "fo:font-weight": "normal",
                "fo:font-style": "normal",
                "fo:color": "inherited",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "center",
                "svg:fill": "#FFC947",
                "fill-pattern": "solid",
                "line-width": "2pt",
                "line-color": "inherited",
                "line-pattern": "solid",
                "border-line-color": "#FFC947",
                "border-line-width": "0pt",
                "border-line-pattern": "inherited",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
                "arrow-end-class": "org.xmind.arrowShape.none",
            },
        },
        "summaryTopic": {
            "id": uid(),
            "properties": {
                "fo:font-family": "Montserrat",
                "fo:font-size": "14pt",
                "fo:font-weight": "400",
                "fo:font-style": "normal",
                "fo:color": "inherited",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "center",
                "svg:fill": "#E46D57",
                "fill-pattern": "none",
                "line-width": "inherited",
                "line-color": "inherited",
                "line-pattern": "inherited",
                "border-line-color": "#E46D57",
                "border-line-width": "2",
                "border-line-pattern": "inherited",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "line-class": "org.xmind.branchConnection.roundedElbow",
                "arrow-end-class": "inherited",
            },
        },
        "calloutTopic": {
            "id": uid(),
            "properties": {
                "fo:font-family": "Montserrat",
                "fo:font-size": "14pt",
                "fo:font-weight": "400",
                "fo:font-style": "normal",
                "fo:color": "inherited",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "left",
                "svg:fill": "#E46D57",
                "fill-pattern": "solid",
                "line-width": "inherited",
                "line-color": "inherited",
                "line-pattern": "inherited",
                "border-line-color": "#E46D57",
                "border-line-width": "inherited",
                "border-line-pattern": "inherited",
                "shape-class": "org.xmind.topicShape.roundedRect",
                "arrow-end-class": "inherited",
            },
        },
        "importantTopic": {
            "id": uid(),
            "properties": {
                "svg:fill": "#6a1f87",
                "fill-pattern": "solid",
                "border-line-color": "#6a1f87",
            },
        },
        "minorTopic": {
            "id": uid(),
            "properties": {
                "svg:fill": "#861f56",
                "fill-pattern": "solid",
                "border-line-color": "#861f56",
            },
        },
        "expiredTopic": {
            "id": uid(),
            "properties": {
                "fo:text-decoration": "line-through",
                "fill-pattern": "none",
            },
        },
        "boundary": {
            "id": uid(),
            "properties": {
                "fo:font-family": "'Montserrat','NeverMind','Microsoft YaHei','PingFang SC','Microsoft JhengHei','sans-serif',sans-serif",
                "fo:font-size": "14pt",
                "fo:font-weight": "400",
                "fo:font-style": "normal",
                "fo:color": "inherited",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "center",
                "svg:fill": "#070D59",
                "fill-pattern": "solid",
                "line-width": "1",
                "line-color": "#070D59",
                "line-pattern": "dash",
                "shape-class": "org.xmind.boundaryShape.roundedRect",
            },
        },
        "summary": {
            "id": uid(),
            "properties": {
                "line-width": "2",
                "line-color": "#070D59",
                "line-pattern": "solid",
                "shape-class": "org.xmind.summaryShape.square",
            },
        },
        "relationship": {
            "id": uid(),
            "properties": {
                "fo:font-family": "'Montserrat','NeverMind','Microsoft YaHei','PingFang SC','Microsoft JhengHei','sans-serif',sans-serif",
                "fo:font-size": "13pt",
                "fo:font-weight": "400",
                "fo:font-style": "normal",
                "fo:color": "inherited",
                "fo:text-transform": "manual",
                "fo:text-decoration": "none",
                "fo:text-align": "center",
                "line-width": "1",
                "line-color": "#070D59",
                "line-pattern": "dot",
                "shape-class": "org.xmind.relationshipShape.curved",
                "arrow-begin-class": "org.xmind.arrowShape.dot",
                "arrow-end-class": "org.xmind.arrowShape.triangle",
            },
        },
        "skeletonThemeId": "e61ab87dcac9e31dc0adba85ce",
        "colorThemeId": "Dark-#1B1E2B-MULTI_LINE_COLORS",
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python yaml-to-xmind.py <yaml文件路径> [输出目录]")
        sys.exit(1)

    yaml_path = Path(sys.argv[1]).resolve()
    output_dir = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else yaml_path.parent

    try:
        doc = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"YAML 解析失败: {e}")
        sys.exit(1)
    if not isinstance(doc, dict):
        print("YAML 文件为空或结构不正确")
        sys.exit(1)

    errors = validate(doc)
    if errors:
        print(f"校验失败（{len(errors)} 处）：")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    root_name = (doc.get("meta") or {}).get("requirement") or "测试用例"
    top_nodes = []

    groups = doc.get("groups")
    if isinstance(groups, list) and groups:
        for gi, g in enumerate(groups):
            color_set = MODULE_COLORS[gi % len(MODULE_COLORS)]
            case_nodes = [build_case_node(c, ci + 1, color_set) for ci, c in enumerate(g["cases"])]
            top_nodes.append(
                {
                    "id": uid(),
                    "title": g["name"],
                    "style": node_style(color_set, is_module=True),
                    "children": {"attached": case_nodes},
                }
            )
    else:
        color_set = MODULE_COLORS[0]
        top_nodes = [build_case_node(c, ci + 1, color_set) for ci, c in enumerate(doc["cases"])]

    root_id = uid()
    root_topic = {
        "id": root_id,
        "class": "topic",
        "title": root_name,
        "structureClass": "org.xmind.ui.logic.right",
        "children": {"attached": top_nodes},
    }

    sheet = {
        "id": uid(),
        "revisionId": uid(),
        "class": "sheet",
        "rootTopic": root_topic,
        "title": root_name,
        "topicOverlapping": "overlap",
        "arrangeableLayerOrder": [root_id],
        "labelSortOrder": "manual",
        "zones": [],
        "extensions": [
            {
                "provider": "org.xmind.ui.skeleton.structure.style",
                "content": {"centralTopic": "org.xmind.ui.logic.right"},
            }
        ],
        "style": {"id": uid(), "properties": {"svg:fill": "#2C2D30"}},
        "theme": get_theme(),
    }

    metadata = {
        "dataStructureVersion": "3",
        "creator": {"name": "case-mindmap", "version": "1.0.0"},
        "layoutEngineVersion": "5",
    }
    manifest = {"file-entries": {"content.json": {}, "metadata.json": {}}}

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"测试用例-{root_name}.xmind"
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.json", json.dumps([sheet], ensure_ascii=False))
        zf.writestr("metadata.json", json.dumps(metadata))
        zf.writestr("manifest.json", json.dumps(manifest))

    print(f"XMind 文件已生成: {output_path}")


if __name__ == "__main__":
    main()
