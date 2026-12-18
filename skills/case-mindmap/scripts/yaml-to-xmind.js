/**
 * 因果链测试用例 YAML → XMind 思维导图
 *
 * 结构：
 *   root(meta.requirement)
 *   └── [分组]
 *       └── N、测试点标题 (labels: priority/tags)
 *           ├── 前置：xxx            (可选)
 *           ├── 预期：xxx            (初始态/纯观察步)
 *           ├── 操作：xxx
 *           │   ├── 预期：xxx
 *           │   └── 操作：下一步
 *           │       └── 预期：xxx
 *           └── 备注                  (可选，无前缀)
 *
 * 用法:
 *   node yaml-to-xmind.js <yaml文件路径> [输出目录]
 *
 * 依赖: npm install js-yaml archiver
 */

const yaml = require('js-yaml');
const fs = require('fs');
const path = require('path');
const { ZipArchive } = require('archiver');
const crypto = require('crypto');

const MODULE_COLORS = [
  { fill: '#FFF0B833', border: '#FFF0B8', line: '#FFF0B8' }, // 浅黄
  { fill: '#CBFFB833', border: '#CBFFB8', line: '#CBFFB8' }, // 浅绿
  { fill: '#DB8FFF33', border: '#DB8FFF', line: '#DB8FFF' }, // 浅紫
  { fill: '#8ABEFF33', border: '#8ABEFF', line: '#8ABEFF' }  // 浅蓝
];

const TAG_LABEL_MAP = {
  uat: '验收',
  core: '核心',
  smoke: '冒烟',
  security: '安全',
  regression: '回归'
};

function uuid() {
  return crypto.randomUUID();
}

function nodeStyle(colorSet, isModule) {
  return {
    id: uuid(),
    properties: {
      'svg:fill': isModule ? colorSet.border : colorSet.fill,
      'fill-pattern': 'solid',
      'border-line-width': '0pt',
      'line-color': colorSet.line,
      'line-width': '2pt',
      'fo:font-size': isModule ? '18pt' : '14pt',
      'fo:font-weight': isModule ? 'bold' : '400',
      'fo:color': isModule ? '#000000' : '#FFFFFF'
    }
  };
}

function toTagLabel(tag) {
  if (!tag) return null;
  const text = String(tag).trim();
  return TAG_LABEL_MAP[text.toLowerCase()] || text;
}

function fmtPre(pre) {
  if (Array.isArray(pre)) return pre.map(p => String(p).trim()).filter(Boolean).join('；');
  return String(pre).trim();
}

function expectTitle(expect) {
  if (Array.isArray(expect)) {
    return '预期：\n' + expect.map((t, i) => `${i + 1}、${String(t).trim()}`).join('\n');
  }
  return `预期：${String(expect).trim()}`;
}

// ========== 校验 ==========

function validate(doc) {
  const errors = [];
  const lists = [];

  if (Array.isArray(doc.groups) && doc.groups.length > 0) {
    doc.groups.forEach((g, gi) => {
      if (!g || !g.name) errors.push(`groups[${gi}] 缺少 name`);
      if (!g || !Array.isArray(g.cases) || g.cases.length === 0) {
        errors.push(`groups[${gi}] 缺少 cases`);
        return;
      }
      lists.push({ scope: `分组「${g.name}」`, cases: g.cases });
    });
  } else if (Array.isArray(doc.cases) && doc.cases.length > 0) {
    lists.push({ scope: 'cases', cases: doc.cases });
  } else {
    errors.push('未找到 cases 或 groups');
  }

  for (const { scope, cases } of lists) {
    cases.forEach((c, ci) => {
      const tag = `${scope} 第${ci + 1}条${c && c.title ? `「${c.title}」` : ''}`;
      if (!c || !c.title) {
        errors.push(`${tag}: 缺少 title`);
        return;
      }
      if (!Array.isArray(c.steps) || c.steps.length === 0) {
        errors.push(`${tag}: steps 不能为空`);
        return;
      }
      let seenAction = false;
      c.steps.forEach((s, si) => {
        const stag = `${tag} steps[${si}]`;
        if (!s || typeof s !== 'object') {
          errors.push(`${stag}: 必须是对象`);
          return;
        }
        const hasAction = typeof s.action === 'string' && s.action.trim() !== '';
        const hasExpect = s.expect !== undefined && s.expect !== null;
        if (!hasAction && !hasExpect) {
          errors.push(`${stag}: 缺少 action 或 expect`);
          return;
        }
        if (hasAction) {
          seenAction = true;
        } else if (seenAction) {
          errors.push(`${stag}: 纯 expect 步骤只能出现在 steps 开头`);
        }
        if (hasExpect) {
          if (Array.isArray(s.expect)) {
            if (s.expect.length === 0) errors.push(`${stag}: expect 数组不能为空`);
            if (s.expect.some(x => x == null || String(x).trim() === '')) {
              errors.push(`${stag}: expect 数组包含空项`);
            }
          } else if (String(s.expect).trim() === '') {
            errors.push(`${stag}: expect 不能为空字符串`);
          }
        }
        if (hasAction && !hasExpect && si === c.steps.length - 1) {
          errors.push(`${stag}: 最后一步的 action 缺少 expect（纯构造步骤后必须还有下一步）`);
        }
      });
    });
  }

  return errors;
}

// ========== 节点构建 ==========

function makeNode(title, colorSet, labels) {
  const node = {
    id: uuid(),
    title,
    style: nodeStyle(colorSet, false)
  };
  if (labels && labels.length > 0) node.labels = labels;
  return node;
}

function buildActionNode(step, nextNode, colorSet) {
  const node = makeNode(`操作：${String(step.action).trim()}`, colorSet);
  const children = [];
  if (step.expect !== undefined && step.expect !== null) {
    children.push(makeNode(expectTitle(step.expect), colorSet));
  }
  if (step.note) {
    children.push(makeNode(String(step.note).trim(), colorSet));
  }
  if (nextNode) children.push(nextNode);
  if (children.length > 0) node.children = { attached: children };
  return node;
}

function buildChainNodes(steps, colorSet) {
  const top = [];
  let i = 0;

  // 开头的纯 expect 步骤 → 测试点的直接子节点
  while (i < steps.length && !steps[i].action) {
    const s = steps[i];
    const node = makeNode(expectTitle(s.expect), colorSet);
    if (s.note) {
      node.children = { attached: [makeNode(String(s.note).trim(), colorSet)] };
    }
    top.push(node);
    i++;
  }

  // 其余步骤：从后往前串成链
  let chain = null;
  for (let j = steps.length - 1; j >= i; j--) {
    chain = buildActionNode(steps[j], chain, colorSet);
  }
  if (chain) top.push(chain);
  return top;
}

function buildCaseNode(c, num, colorSet) {
  const labels = [];
  if (c.priority) labels.push(String(c.priority));
  if (Array.isArray(c.tags)) {
    c.tags.map(toTagLabel).filter(Boolean).forEach(t => labels.push(t));
  }

  const children = [];
  if (c.pre) {
    const preText = fmtPre(c.pre);
    if (preText) children.push(makeNode(`前置：${preText}`, colorSet));
  }
  children.push(...buildChainNodes(c.steps, colorSet));
  if (c.note) {
    children.push(makeNode(String(c.note).trim(), colorSet));
  }

  const node = makeNode(`${num}、${String(c.title).trim()}`, colorSet, labels);
  if (children.length > 0) node.children = { attached: children };
  return node;
}

// ========== 模板样式 ==========

function getTheme() {
  return {
    map: {
      id: uuid(),
      properties: {
        "svg:fill": "#2C2D30",
        "multi-line-colors": "#FFF0B8 #CBFFB8 #DB8FFF #8ABEFF",
        "color-list": "#2C2D30 #E2DFD4 #D7E3D4 #CBBCD2 #B9C3D0",
        "line-tapered": "none"
      }
    },
    centralTopic: {
      id: uuid(),
      properties: {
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
        "alignment-by-level": "actived"
      }
    },
    mainTopic: {
      id: uuid(),
      properties: {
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
        "arrow-end-class": "inherited"
      }
    },
    subTopic: {
      id: uuid(),
      properties: {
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
        "arrow-end-class": "inherited"
      }
    },
    floatingTopic: {
      id: uuid(),
      properties: {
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
        "arrow-end-class": "org.xmind.arrowShape.none"
      }
    },
    summaryTopic: {
      id: uuid(),
      properties: {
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
        "arrow-end-class": "inherited"
      }
    },
    calloutTopic: {
      id: uuid(),
      properties: {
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
        "arrow-end-class": "inherited"
      }
    },
    importantTopic: {
      id: uuid(),
      properties: {
        "svg:fill": "#6a1f87",
        "fill-pattern": "solid",
        "border-line-color": "#6a1f87"
      }
    },
    minorTopic: {
      id: uuid(),
      properties: {
        "svg:fill": "#861f56",
        "fill-pattern": "solid",
        "border-line-color": "#861f56"
      }
    },
    expiredTopic: {
      id: uuid(),
      properties: {
        "fo:text-decoration": "line-through",
        "fill-pattern": "none"
      }
    },
    boundary: {
      id: uuid(),
      properties: {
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
        "shape-class": "org.xmind.boundaryShape.roundedRect"
      }
    },
    summary: {
      id: uuid(),
      properties: {
        "line-width": "2",
        "line-color": "#070D59",
        "line-pattern": "solid",
        "shape-class": "org.xmind.summaryShape.square"
      }
    },
    relationship: {
      id: uuid(),
      properties: {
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
        "arrow-end-class": "org.xmind.arrowShape.triangle"
      }
    },
    skeletonThemeId: "e61ab87dcac9e31dc0adba85ce",
    colorThemeId: "Dark-#1B1E2B-MULTI_LINE_COLORS"
  };
}

// ========== 主流程 ==========

async function main() {
  const args = process.argv.slice(2);
  if (args.length < 1) {
    console.error('用法: node yaml-to-xmind.js <yaml文件路径> [输出目录]');
    process.exit(1);
  }

  const yamlPath = path.resolve(args[0]);
  const outputDir = args[1] ? path.resolve(args[1]) : path.dirname(yamlPath);

  const doc = yaml.load(fs.readFileSync(yamlPath, 'utf-8'));
  if (!doc) {
    console.error('YAML 文件为空或解析失败');
    process.exit(1);
  }

  const errors = validate(doc);
  if (errors.length > 0) {
    console.error(`校验失败（${errors.length} 处）：`);
    errors.forEach(e => console.error(`  - ${e}`));
    process.exit(1);
  }

  const rootName = doc.meta?.requirement || '测试用例';
  const topNodes = [];
  let colorIdx = 0;

  if (Array.isArray(doc.groups) && doc.groups.length > 0) {
    doc.groups.forEach((g, gi) => {
      const colorSet = MODULE_COLORS[(colorIdx++) % MODULE_COLORS.length];
      const caseNodes = g.cases.map((c, ci) => buildCaseNode(c, ci + 1, colorSet));
      const groupNode = {
        id: uuid(),
        title: g.name,
        style: nodeStyle(colorSet, true),
        children: { attached: caseNodes }
      };
      topNodes.push(groupNode);
    });
  } else {
    const colorSet = MODULE_COLORS[0];
    doc.cases.forEach((c, ci) => topNodes.push(buildCaseNode(c, ci + 1, colorSet)));
  }

  const rootId = uuid();
  const rootTopic = {
    id: rootId,
    class: 'topic',
    title: rootName,
    structureClass: 'org.xmind.ui.logic.right',
    children: { attached: topNodes }
  };

  const sheetId = uuid();
  const sheet = {
    id: sheetId,
    revisionId: uuid(),
    class: 'sheet',
    rootTopic,
    title: rootName,
    topicOverlapping: 'overlap',
    arrangeableLayerOrder: [rootId],
    labelSortOrder: 'manual',
    zones: [],
    extensions: [
      {
        provider: 'org.xmind.ui.skeleton.structure.style',
        content: { centralTopic: 'org.xmind.ui.logic.right' }
      }
    ],
    style: {
      id: uuid(),
      properties: { 'svg:fill': '#2C2D30' }
    },
    theme: getTheme()
  };

  const contentJson = JSON.stringify([sheet]);
  const metadataJson = JSON.stringify({
    dataStructureVersion: '3',
    creator: { name: 'case-mindmap', version: '1.0.0' },
    layoutEngineVersion: '5'
  });
  const manifestJson = JSON.stringify({
    'file-entries': {
      'content.json': {},
      'metadata.json': {}
    }
  });

  fs.mkdirSync(outputDir, { recursive: true });
  const outputPath = path.join(outputDir, `测试用例-${rootName}.xmind`);
  const output = fs.createWriteStream(outputPath);
  const archive = new ZipArchive({ zlib: { level: 9 } });

  return new Promise((resolve, reject) => {
    output.on('close', () => {
      console.log(`XMind 文件已生成: ${outputPath}`);
      resolve();
    });
    archive.on('error', reject);
    archive.pipe(output);
    archive.append(contentJson, { name: 'content.json' });
    archive.append(metadataJson, { name: 'metadata.json' });
    archive.append(manifestJson, { name: 'manifest.json' });
    archive.finalize();
  });
}

main().catch(err => {
  console.error('错误:', err.message);
  process.exit(1);
});
