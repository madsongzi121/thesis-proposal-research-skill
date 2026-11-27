/**
 * deck-data.js
 * 数据与表现分离：学术汇报逐页结构化数据与引文映射
 */

const DECK_METADATA = {
  title: "学术汇报离线交互演示系统",
  subtitle: "多模态研究成果汇报骨架 (基于Web标准工程)",
  author: "学术课题组",
  affiliation: "数字人文与交互计算实验室",
  date: "2026年10月",
  total_pages: 3,
  provenance_note: "本演示模板采用全合成示例数据，不含未经授权的私人田野照片或受保护文物原书切图。"
};

const PAGES = [
  {
    page: 1,
    title: "学术汇报离线HTML交互演示系统",
    subtitle: "研究生学位论文开题汇报 / 毕业设计答辩",
    kicker: "ACADEMIC INTERACTIVE PRESENTATION DECK",
    byline: "学术课题组 ｜ 数字人文与交互计算实验室 ｜ 2026年10月",
    layout: "cover",
    blocks: [
      {
        heading: "演示系统核心定位",
        text: "将复杂的学术论证、逐句引文、多维图表与文物数字化资产构建为离线独立运行的现代化交互式演示系统，恪守 0 Uncaught Errors 底线，支持本地启动与多模态分级交付。"
      }
    ],
    speaking_focus: "开场陈述：向评委介绍研究课题定位与多模态交付矩阵，说明 Web 演示系统采用完全离线数据驱动架构。",
    proposal_source: "开题报告 1.1 研究背景与立题依据"
  },
  {
    page: 2,
    title: "研究方法与论证框架",
    subtitle: "双重证据法考据与跨屏情境工具的协同映射",
    kicker: "RESEARCH METHODOLOGY & EVIDENCE FRAMEWORK",
    layout: "two-column-evidence",
    blocks: [
      {
        heading: "01 史学考据后台指导",
        text: "以二重证据法及现代学术批判为参照，将地下新出实物材料与传世典籍记载相互参照，梳理知识单元（KU）与来源依据，确立展陈叙事的真实性边界。[1]"
      },
      {
        heading: "02 跨屏具身交互转译",
        text: "围绕大屏宏观沉浸情境与手持端随身工具分工，将考证后的文化知识转化为具身可感知的手持操作（现代考古工具/古代简册工具），形成连贯体验。[2]"
      }
    ],
    evidence_cards: [
      {
        id: "synthetic-diagram-01",
        src: "assets/synthetic/diagram1.svg",
        title: "图1 双重证据法与交互映射框架示意",
        caption: "合成矢量示意图 · 严禁虚构实物文物"
      },
      {
        id: "synthetic-evidence-01",
        src: "assets/synthetic/evidence1.svg",
        title: "图2 知识单元与文物证据溯源图谱",
        caption: "合成文物标引图谱 · 点击可呼出高清证据卡"
      }
    ],
    speaking_focus: "重点论述史学方法如何作为后台指导，而非直接异化为前台闯关游戏；点击图表可实时放大查看证据链。",
    proposal_source: "开题报告 2.2 理论模型与方法论设计"
  },
  {
    page: 3,
    title: "多模态交付与验收指标",
    subtitle: "工程理性原则下的多模块分级判定与0 Uncaught Errors底线",
    kicker: "MULTIMODAL DELIVERY & ACCEPTANCE RUBRIC",
    layout: "metrics-matrix",
    blocks: [
      {
        heading: "01 0 Uncaught Errors 质量底线",
        text: "在离线环境下以控制台 0 未捕获异常（无脚本崩溃、核心本地资源无404）为核心底线；理性包容第三方字体回退与CSS前缀等无害 Warning，拒绝教条卡死交付。[3]"
      },
      {
        heading: "02 多模态分级交付验收",
        text: "在毕业设计成果包中，PPTX与高清PNG序列属于正式完工成果；Web原型即使偶发入口缺失，严格出具定向补正通知，绝不全盘一刀切推翻已有正式设计。[4]"
      }
    ],
    speaking_focus: "总结汇报工程标准：既坚持 Web 原型的真实交互可供性，又落实多模态成果的模块化分级容差保护。",
    proposal_source: "开题报告 3.4 成果交付与技术审计规范"
  }
];

const CITATIONS = {
  "1": {
    id: 1,
    author: "王国维",
    title: "古史新证：王国维最后的讲义",
    source: "北京: 清华大学出版社",
    year: 1925,
    note: "二重证据法经典表述：吾辈生于今日，幸于纸上之材料外，更得地下之新材料。"
  },
  "2": {
    id: 2,
    author: "Zimmerman, J., Forlizzi, J., & Evenson, S.",
    title: "Research through design as a method for interaction design research in HCI",
    source: "Proceedings of CHI 2007",
    year: 2007,
    doi: "10.1145/1240624.1240704"
  },
  "3": {
    id: 3,
    author: "全国高等院校计算机基础教育研究会",
    title: "数字媒体与人机交互工程化交付标准",
    source: "学术规范指引",
    year: 2024
  },
  "4": {
    id: 4,
    author: "国务院学位委员会设计学学科评议组",
    title: "设计学研究生学位论文与毕业设计多模态成果验收指南",
    source: "高等教育研究",
    year: 2023
  }
};
