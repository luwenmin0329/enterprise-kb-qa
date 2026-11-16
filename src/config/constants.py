"""
常量定义模块（骨架）

职责：存放不随部署环境变化的固定常量。
与 settings.py 的分工：settings 管 .env 可配置项，constants 管代码级固定常量。

对应文档：SDD 3.5.1 角色枚举 / 3.5.2 角色-资源映射 / 3.4.5 置信度 / 5.3 全局错误码
"""

# ── 所属端（SDD 1.1）──
ENDPOINT_CONSUMER = "consumer"   # 消费者端
ENDPOINT_EMPLOYEE = "employee"   # 员工端

# ── 角色枚举（SDD 3.5.1，5 类角色）──
# 注意：使用简称，与 SDD 3.5.2 映射表表头及 chunk 元数据示例 allowed_roles 一致
# SDD 3.5.1 全称对照：消费者 / 普通客服 / 运营人员 / 新入职员工 / 管理员
ROLE_CONSUMER = "消费者"   # 角色ID 1
ROLE_SERVICE = "客服"      # 角色ID 2
ROLE_OPERATION = "运营"    # 角色ID 3
ROLE_TRAINEE = "新人"      # 角色ID 4
ROLE_ADMIN = "管理员"      # 角色ID 5

ROLE_LIST = [ROLE_CONSUMER, ROLE_SERVICE, ROLE_OPERATION, ROLE_TRAINEE, ROLE_ADMIN]

# ── 资源标识（SDD 3.5.2 十项 + 已确认新增 consumer_public）──
# 说明：consumer_public 为已确认新增（2026-09-14），SDD 3.5.2 映射表需补一行；
# 对应 B 的模拟数据生成时必须给消费者可访问文档打此标签（见 claude-read.md 问题 13）
RESOURCE_AFTER_SALES_SOP = "after_sales_sop"       # 售后SOP
RESOURCE_PLATFORM_RULES = "platform_rules"         # 平台规则
RESOURCE_COUPON_RULES = "coupon_rules"             # 券使用规则
RESOURCE_COUPON_CONFIG = "coupon_config"           # 券模板配置
RESOURCE_TICKET_PUBLIC = "ticket_public"           # 公开工单
RESOURCE_TICKET_SENSITIVE = "ticket_sensitive"     # 敏感工单
RESOURCE_OPERATION_REVIEW = "operation_review"     # 运营复盘
RESOURCE_TRAINING_MANUAL = "training_manual"       # 培训手册
RESOURCE_PRODUCT_DATA = "product_data"             # 商品资料
RESOURCE_REDEMPTION_STATS = "redemption_stats"     # 核销统计
RESOURCE_CONSUMER_PUBLIC = "consumer_public"       # 消费者公开规则（已确认新增）

RESOURCE_LIST = [
    RESOURCE_AFTER_SALES_SOP,
    RESOURCE_PLATFORM_RULES,
    RESOURCE_COUPON_RULES,
    RESOURCE_COUPON_CONFIG,
    RESOURCE_TICKET_PUBLIC,
    RESOURCE_TICKET_SENSITIVE,
    RESOURCE_OPERATION_REVIEW,
    RESOURCE_TRAINING_MANUAL,
    RESOURCE_PRODUCT_DATA,
    RESOURCE_REDEMPTION_STATS,
    RESOURCE_CONSUMER_PUBLIC,
]

# ── 意图分类（SDD 3.2.1 / 3.2.2）──
# 已确认（claude-read.md 问题 14）：意图识别用 LLM 分类（DeepSeek JSON mode），不走规则匹配
CONSUMER_INTENT_PRESALE = "售前"
CONSUMER_INTENT_LOGISTICS = "物流"
CONSUMER_INTENT_RETURN = "退换货"
CONSUMER_INTENT_PRICE_PROTECTION = "价保"
CONSUMER_INTENT_COMPLAINT = "投诉"

CONSUMER_INTENT_LIST = [
    CONSUMER_INTENT_PRESALE,
    CONSUMER_INTENT_LOGISTICS,
    CONSUMER_INTENT_RETURN,
    CONSUMER_INTENT_PRICE_PROTECTION,
    CONSUMER_INTENT_COMPLAINT,
]

EMPLOYEE_INTENT_AFTER_SALES = "售后纠纷"
EMPLOYEE_INTENT_OPERATION = "运营规则"
EMPLOYEE_INTENT_TRAINING = "新人培训"

EMPLOYEE_INTENT_LIST = [
    EMPLOYEE_INTENT_AFTER_SALES,
    EMPLOYEE_INTENT_OPERATION,
    EMPLOYEE_INTENT_TRAINING,
]

# ── 置信度等级（SDD 3.4.5）──
CONFIDENCE_LEVEL_HIGH = "高"   # > CONFIDENCE_HIGH
CONFIDENCE_LEVEL_MID = "中"    # CONFIDENCE_MID ~ CONFIDENCE_HIGH
CONFIDENCE_LEVEL_LOW = "低"    # < CONFIDENCE_MID

# 置信度公式权重（SDD 3.4.5，代码级固定，不进 .env）
WEIGHT_RETRIEVAL = 0.4
WEIGHT_COVERAGE = 0.3
WEIGHT_CONSISTENCY = 0.3

# ── 检索候选参数（SDD 3.4.3 + 已确认参数）──
CANDIDATE_TOP_N = 20       # 向量 / BM25 各自召回 Top-20
CONSISTENCY_TOP_N = 3      # consistency_score 取 Top-3 片段（已确认：两两 Jaccard 平均）
# 检索相似度下限（SDD 13.2「检索相似度过低 → 4002」，2026-09-15 三方确认）：
# 稠密向量对无关 query 也有 0.2~0.4 正相似度，不设下限「检索为空」永不成立；
# 实测相关 query 0.70+、无关 0.25~0.44，取 0.5
RETRIEVAL_SIM_FLOOR = 0.5

# ── 全局错误码（SDD 5.3，统一由 API 层返回；模块内部异常使用同一套码）──
CODE_SUCCESS = 0
CODE_PARAM_ERROR = 1001              # 参数错误
CODE_UNAUTHORIZED = 1002             # 未登录
CODE_PERMISSION_DENIED = 1003        # 无权限
CODE_LLM_ERROR = 2001                # 大模型调用失败
CODE_LLM_TIMEOUT = 2002              # 大模型超时
CODE_MCP_ERROR = 3001                # MCP 工具调用失败
CODE_MCP_TIMEOUT = 3002              # MCP 工具超时
CODE_VECTOR_ERROR = 4001             # 向量检索失败
CODE_RETRIEVAL_EMPTY = 4002          # 检索结果为空
CODE_DB_ERROR = 5001                 # 数据库操作失败
CODE_NOT_FOUND = 5002                # 数据不存在
