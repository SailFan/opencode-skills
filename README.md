# opencode-skills

OpenCode 测试相关 skill 集合。以 `case-mindmap` 为主入口，覆盖「需求预检 → 生成脑图用例 → 评审用例 → 测试数据」链路。

## 目录结构

```
opencode-skills/
├── link.ps1                          # 把 skills/ 下的 skill 挂载到 OpenCode（junction）
└── skills/
    ├── case-mindmap/                 # 【主】按因果链格式生成用例并转 XMind
    │   ├── SKILL.md
    │   ├── references/format.md
    │   └── scripts/
    │       ├── requirements.txt
    │       ├── pdf-extract.py        # PDF 抽文本 + 渲染页图
    │       └── yaml-to-xmind.py      # YAML → XMind（含格式校验）
    ├── case-review/                  # 评审已有用例，输出分级问题清单
    │   ├── SKILL.md
    │   └── scripts/xmind-dump.py     # 导出 .xmind 树结构为文本
    ├── requirement-review/           # 需求预检，输出提问清单
    │   └── SKILL.md
    ├── test-data/                    # 测试数据与构造方案
    │   └── SKILL.md
    └── skill-creator/                # 新建/维护 skill 的统一规范
        └── SKILL.md
```

## 安装与换电脑恢复

1. 克隆仓库到任意位置（推荐 `C:\Users\admin022\.config\opencode\opencode-skills`）。
2. 挂载 skill 到 OpenCode：

```powershell
cd <仓库目录>
powershell -ExecutionPolicy Bypass -File .\link.ps1
```

脚本会为 `skills/` 下每个子目录在 `%USERPROFILE%\.config\opencode\skills\` 创建 junction，之后修改仓库文件即时生效。

3. 安装脚本依赖（一次性）：

```powershell
python -m pip install -r skills\case-mindmap\scripts\requirements.txt
```

依赖：`pypdf`、`pymupdf`、`pyyaml`。

## 各 skill 说明

### 1. case-mindmap（主入口）

**作用**：按「因果链」脑图格式生成测试用例并转成 `.xmind`。

**格式**：每个测试点是一条「预期 → 操作 → 预期 → 操作…」链：

```
N、测试点标题
├── 前置：xxx（可选）
├── 预期：本步结果
├── 操作：下一步动作
│   ├── 预期：该动作结果
│   └── 操作：再下一步
│       └── 预期：...
└── 备注（无前缀，可选）
```

**怎么用**：直接告诉 OpenCode 需求材料目录和输出目录，例如：

> 需求文档在 `C:\Users\admin022\Desktop\xminder`，测试用例生成到 `C:\Users\admin022\Desktop\xminder`

**自动流程**：
1. 递归扫描输入目录：`pdf / png / jpg / webp / md / txt`
2. PDF 自动调用 `pdf-extract.py` 抽文本并渲染页面图，截图用视觉解析
3. 清晰度检查：流程不清、规则缺失、材料冲突时先输出编号问题清单，等用户回答（也可回复「按默认理解继续」，假设写入备注）
4. 生成临时 YAML，按格式校验并转为 `.xmind`（白底黑字、逻辑图向右布局）
5. 转换成功后删除临时 YAML，输出目录只保留 `测试用例-<需求名>.xmind`

**输出**：`<输出目录>/测试用例-<需求名>.xmind`

**两种产出方式**：
1. **生成新文件**：输出目录 → `测试用例-<需求名>.xmind`；同一需求重复生成会覆盖同名文件。
2. **追加到历史文件**：输出目标给一个已存在的 `.xmind` 路径 → 新测试点追加进该文件，保留原内容和编号：
   - 按分组名匹配：已有分组则追加到末尾，编号续接（最大编号 +1）；新分组从 1 开始
   - 已有节点内容、样式不变；新节点沿用白底黑字样式
   - 不做自动去重，追加前可用 `xmind-dump.py` 查看原结构

**脚本**（由 agent 自动调用，通常无需手动执行）：

```powershell
# PDF 解析：文本 + 每页渲染图
python skills\case-mindmap\scripts\pdf-extract.py <pdf路径> [输出目录]

# YAML → XMind（新文件）
python skills\case-mindmap\scripts\yaml-to-xmind.py <yaml路径> <输出目录>

# YAML → 追加到已有 XMind
python skills\case-mindmap\scripts\yaml-to-xmind.py <yaml路径> <已有xmind路径>
```

### 2. case-review

**作用**：评审已有测试用例（优先 `case-mindmap` 生成的 `.xmind` / 因果链 YAML），对照需求材料找覆盖缺口、不可判定预期、缺前置数据、边界遗漏、格式不合规。

**怎么用**：

> 帮我评审 `C:\Users\admin022\Desktop\xminder\测试用例-xxx.xmind`，需求文档在 `C:\Users\admin022\Desktop\xminder`

**输出**：分级问题清单（L1 必须改 / L2 建议改 / L3 可选），每条带位置与修改建议；对照需求时附覆盖矩阵。未经确认不会覆盖原文件。

**辅助脚本**：

```powershell
python skills\case-review\scripts\xmind-dump.py <xmind路径>
```

### 3. requirement-review

**作用**：需求评审预检，不生成用例。读取需求截图/原型图、PDF、Markdown，找出歧义、缺失验收口径、图文冲突、流程分支缺失、接口契约缺失、范围不清，输出编号问题清单和提问建议。

**怎么用**：

> 帮我评审 `C:\Users\admin022\Desktop\xminder` 里的需求文档，有什么问题

**输出**：需求摘要 + 按影响排序的编号问题清单（含原文位置、影响、建议确认选项）。

### 4. test-data

**作用**：根据需求或用例生成测试数据方案，包括基础数据、场景数据、边界/异常数据、构造方式（后台配置/GM/接口/SQL）和清理方式；可按需生成 YAML/JSON fixture。

**怎么用**：

> 根据这份用例生成测试数据方案：`...\测试用例-xxx.xmind`

**输出**：按场景划分的数据表 + 待确认项。不写真实生产数据或密钥。

### 5. skill-creator

**作用**：新建、修改、维护 OpenCode skill 的统一规范，包括目录结构、触发词写法、脚本规范、挂载验证、README 同步与提交推送。

**怎么用**：

> 帮我按 skill-creator 的规范新建一个 skill：xxx

**输出**：符合仓库约定的 skill 目录（`SKILL.md` + 可选 `references/`、`scripts/`），并完成挂载与提交。

## 说明

- 旧的 `testcase` skill 仅保留给旧版 YAML 用例（case-schema），触发范围已收窄；新需求出用例统一走 `case-mindmap`。
- 生成的用例产物（`.xmind` / `.yaml`）不要提交到本仓库，放在对应业务项目的输出目录即可。

## 提交代码

```powershell
cd C:\Users\admin022\.config\opencode\opencode-skills
git status
git add -A
git commit -m "说明本次改动"
git push
```
