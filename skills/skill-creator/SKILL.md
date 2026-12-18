---
name: skill-creator
description: 创建、修改、维护 OpenCode skill。用于新建 skill、调整 skill 的触发词/流程/目录结构、检查 skill 是否符合本仓库规范、挂载并提交 skill。用户提到"新建 skill、写一个 skill、改 skill、优化 skill、skill 规范、添加 skill"时触发。
---

# skill-creator

> 本仓库所有 skill 的统一建设规范。目标：每个 skill 触发边界清晰、内容精炼、脚本可复现、能在任意电脑恢复。

## 1. 仓库约定

```
opencode-skills/
├── README.md                 # 总说明，新增 skill 后同步更新
├── link.ps1                  # 自动挂载 skills/ 下全部子目录
└── skills/
    └── <skill-name>/
        ├── SKILL.md          # 必须：frontmatter + 指令正文
        ├── references/       # 可选：长格式说明、样例、清单
        ├── scripts/          # 可选：确定性脚本（统一 Python）
        └── assets/           # 可选：静态输入资料（谨慎提交大文件）
```

- 一个一级子目录 = 一个 skill，目录名与 frontmatter `name` 一致，用小写连字符（如 `case-mindmap`）。
- 脚本统一 Python 3，依赖写进 `scripts/requirements.txt`，不引入 Node/npm。
- 生成的用例、`.xmind`、`node_modules`、临时文件不入库；`.gitignore` 已忽略 `*.xmind`、`node_modules/`、`.idea/`。
- 大文件（PDF/图片）不要放进仓库；确实需要参考时放业务项目目录，在 skill 里写路径约定。

## 2. 新建 skill 流程

1. **确认边界**：这个 skill 解决什么反复出现的问题？和现有 skill 的职责是否重叠？
   - 查看 `skills/` 下已有 skill 的 `description`，避免触发词冲突。
2. **命名与触发**：
   - `name`：小写连字符，简短明确。
   - `description`：以一句话说清「做什么 + 何时触发」，列出用户可能的说法（中文关键词）；写明与相邻 skill 的边界（如"xx 请用 yy-skill"）。
3. **写 SKILL.md**：
   - 结构建议：`# 名称` → `## 使用方式`（用户怎么提需求）→ `## 核心规则/流程` → `## 输出格式` → `## 自检` → `## 禁止事项`。
   - 主体保持精炼，长内容拆到 `references/`。
   - 能确定性执行的步骤写成脚本放进 `scripts/`，SKILL.md 只写何时调用、参数、输出。
   - 明确「agent 自动执行，不要让用户手动跑脚本」。
4. **挂载并验证**：
   ```powershell
   cd <仓库目录>
   powershell -ExecutionPolicy Bypass -File .\link.ps1
   ```
   确认 `%USERPROFILE%\.config\opencode\skills\<name>` junction 指向仓库内该目录，并实际触发一次验证。
5. **更新 README.md**：在目录结构和「各 skill 说明」中补充新 skill 的作用、用法、输入输出。
6. **提交推送**：
   ```powershell
   git status
   git add -A
   git commit -m "feat/docs/fix: 说明"
   git push
   ```

## 3. 修改已有 skill 的规则

- 改触发词前先确认不会和别的 skill 抢触发。
- 改流程规则时同步检查 `references/` 和关联 skill 是否引用了旧规则。
- 改脚本后必须用样例跑通再提交；临时样例不要提交进仓库。
- 删除/合并 skill 时更新 README 和 `link.ps1` 挂载结果（删掉旧 junction）。

## 4. 自检清单

- [ ] `SKILL.md` 有合法 frontmatter（`name`、`description`）
- [ ] `description` 包含明确触发词，且与其他 skill 不冲突
- [ ] 正文精炼，长内容在 `references/`
- [ ] 脚本有依赖清单，统一 Python，且实测可运行
- [ ] 没有把用例产物、临时文件、大文件提交进仓库
- [ ] `link.ps1` 已执行，OpenCode 能识别该 skill
- [ ] README 已同步更新
- [ ] 已 `git commit` 并 `git push`

## 5. 禁止事项

- 禁止创建职责与现有 skill 重叠的新 skill；优先扩展现有 skill。
- 禁止把 skill 里能确定性完成的工作留给模型自由发挥（优先写脚本）。
- 禁止在 skill 文档里写死本机绝对路径（用相对路径、用户传入目录或 `%TEMP%`）。
- 禁止提交 `*.xmind`、`node_modules`、`.idea` 或大体积素材。
