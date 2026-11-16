"""
提示词配置模块（骨架）

职责：集中管理双端 Agent 提示词与约束规则（SDD 8.2 大模型输出安全）。
提示词具体内容在 Agent 实现阶段（M3-5 之后）补充，本文件先占位。

写提示词时必须遵守的约束（SDD 3.2.x 各 Agent 提示词核心约束）：
- 意图识别：LLM 分类，要求输出 JSON（DeepSeek JSON mode，已确认，见 claude-read.md 问题 14）
- 消费者端（SDD 3.2.1）：语气亲和简洁口语化；禁止编造订单/物流信息；
  投诉纠纷类直接转人工不自行答复；低置信度输出转人工话术
- 员工端（SDD 3.2.2~3.2.5）：禁止编造、必须基于检索片段；
  回答必须附原文引用（reference_list）；运营规则类必须附文档版本号
"""

# TODO(M3)：以下均为占位符，实现 Agent 时填写具体提示词
# 消费者 AI 客服系统提示词
PROMPT_CONSUMER_SYSTEM = ""

# 消费者端意图识别提示词（输出 JSON：{"intent": "售前/物流/退换货/价保/投诉"}）
PROMPT_INTENT_CONSUMER = ""

# 员工端总调度意图识别提示词（输出 JSON：{"intent": "售后纠纷/运营规则/新人培训"}）
PROMPT_INTENT_DISPATCHER = ""

# 售后纠纷 Agent 提示词
PROMPT_AFTER_SALES = ""

# 运营规则 Agent 提示词
PROMPT_OPERATION = ""

# 新人培训 Agent 提示词
PROMPT_TRAINING = ""
