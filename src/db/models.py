"""
数据库模型（M2-1）

职责：按 SDD 第 4 章定义 6 张核心表的 SQLAlchemy ORM 模型，并按 SDD 8.3/8.4 补充 2 张日志表（tool_call_log / unauthorized_log）。
对应文档：SDD 4.1.1~4.1.6 表结构 / 4.1.7 索引设计 / SDD-SUPPLEMENT 1.4（Demo 用 SQLite，可切换）

设计约定：
- Demo 默认 SQLite，生产可切 PostgreSQL（.env 的 DB_TYPE），因此不写死方言 SQL：
  * 自增主键用 BigInteger + with_variant(Integer, "sqlite")，两种库都能自增
  * JSON 字段用 sqlalchemy.JSON（SQLite 存序列化文本，PG 存 JSON 类型）
- 表结构以本文件为唯一权威（SDD-SUPPLEMENT 13.1：第 3 轮结束冻结，负责人 B），
  migrations/001_init.sql 是与之等价的生产 PG 建表参考脚本
- 模拟业务数据（商品/券/订单，SDD 4.3）不建表，只存 data/raw/ JSON 文件（已确认，2026-09-15）；
  工单数据双写：data/raw/tickets/ JSON + 本模块 work_order_meta 表（已确认，2026-09-15）

密码哈希说明（供 C 的登录接口对齐）：
- sys_user.password_hash 存标准 bcrypt 哈希（$2b$ 开头），
  校验用 passlib.CryptContext(schemes=["bcrypt"]) 或 bcrypt 库均可
"""
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# SQLite 不支持 BIGINT 自增主键，用 variant 在 SQLite 下降级为 INTEGER（rowid 自增）
BigIntPK = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    """所有表的声明式基类。"""


class SysRole(Base):
    """角色表（SDD 4.1.2）。

    allowed_resources 存该角色可访问的资源标识列表（constants.py 的 RESOURCE_*），
    与 src/permissions/rbac.py 的 RESOURCE_ROLE_MAP 互为反向视图，种子数据由 init_db.py 生成。
    """

    __tablename__ = "sys_role"

    role_id: Mapped[int] = mapped_column(Integer, primary_key=True, comment="角色ID（1~5，SDD 3.5.1）")
    role_name: Mapped[str] = mapped_column(String(50), nullable=False, comment="角色名称（简称，与 constants.ROLE_* 一致）")
    allowed_resources: Mapped[list] = mapped_column(JSON, nullable=False, default=list, comment="可访问资源标识列表")
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="", comment="角色说明")


class SysUser(Base):
    """用户表（SDD 4.1.1）。"""

    __tablename__ = "sys_user"
    __table_args__ = (
        Index("ix_sys_user_role_id", "role_id"),  # SDD 4.1.7
    )

    user_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    username: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, comment="账号")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="密码哈希（bcrypt）")
    role_id: Mapped[int] = mapped_column(Integer, ForeignKey("sys_role.role_id"), nullable=False, comment="角色ID，外键")
    endpoint: Mapped[str] = mapped_column(String(20), nullable=False, comment="所属端：consumer/employee")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="创建时间")


class KnowledgeMeta(Base):
    """知识库文档元数据表（SDD 4.1.3）。

    Demo 阶段文档正文存 data/raw/confluence/ 与向量库，本表只存元数据，
    供知识库管理接口（列表/失效标记/版本）与检索过滤使用。
    """

    __tablename__ = "knowledge_meta"
    __table_args__ = (
        Index("ix_knowledge_meta_endpoint", "endpoint"),    # SDD 4.1.7
        Index("ix_knowledge_meta_is_active", "is_active"),  # SDD 4.1.7
    )

    doc_id: Mapped[str] = mapped_column(String(50), primary_key=True, comment="主键，文档ID")
    title: Mapped[str] = mapped_column(String(255), nullable=False, comment="文档标题")
    source: Mapped[str] = mapped_column(String(255), nullable=False, comment="来源，如 confluence://after_sales_sop")
    version: Mapped[str] = mapped_column(String(20), nullable=False, default="v1.0", comment="版本号")
    allowed_roles: Mapped[list] = mapped_column(JSON, nullable=False, default=list, comment="允许访问角色标签（constants.ROLE_*）")
    endpoint: Mapped[str] = mapped_column(String(20), nullable=False, comment="所属端：consumer/employee")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="是否有效（失效文档检索时排除）")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class WorkOrderMeta(Base):
    """工单元数据表（SDD 4.1.4）。

    工单数据双写（已确认）：本表 + data/raw/tickets/ JSON。
    MCP 工单工具（M2-9）读 JSON，本表供管理后台统计/日志关联使用，两边由
    scripts/generate_mock_data.py 保证一致。
    """

    __tablename__ = "work_order_meta"
    __table_args__ = (
        Index("ix_work_order_meta_dispute_type", "dispute_type"),  # SDD 4.1.7
    )

    ticket_id: Mapped[str] = mapped_column(String(50), primary_key=True, comment="主键，工单ID")
    dispute_type: Mapped[str] = mapped_column(String(50), nullable=False, comment="纠纷类型")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="", comment="问题描述")
    solution: Mapped[str] = mapped_column(Text, nullable=False, default="", comment="处理方案")
    result: Mapped[str] = mapped_column(String(50), nullable=False, default="", comment="处理结果")
    allowed_roles: Mapped[list] = mapped_column(JSON, nullable=False, default=list, comment="允许访问角色标签（ticket_public/ticket_sensitive 对应的角色集）")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="创建时间")


class ChatHistory(Base):
    """对话历史表（SDD 4.1.5），同时承担问答日志职责（SDD 3.7.2）。"""

    __tablename__ = "chat_history"
    __table_args__ = (
        Index("ix_chat_history_user_id", "user_id"),      # SDD 4.1.7
        Index("ix_chat_history_created_at", "created_at"),  # SDD 4.1.7
    )

    chat_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="用户ID")
    user_role: Mapped[str] = mapped_column(String(20), nullable=False, comment="用户角色")
    endpoint: Mapped[str] = mapped_column(String(20), nullable=False, comment="所属端：consumer/employee")
    session_id: Mapped[str] = mapped_column(String(50), nullable=False, comment="会话ID")
    query: Mapped[str] = mapped_column(Text, nullable=False, comment="提问内容")
    answer: Mapped[str] = mapped_column(Text, nullable=False, default="", comment="回答内容")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, comment="置信度0-1")
    reference_list: Mapped[list] = mapped_column(JSON, nullable=False, default=list, comment="引用来源")
    tools_called: Mapped[list] = mapped_column(JSON, nullable=False, default=list, comment="调用的工具")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="问答时间")


class UserFeedback(Base):
    """用户反馈表（SDD 4.1.6）。"""

    __tablename__ = "user_feedback"
    __table_args__ = (
        Index("ix_user_feedback_chat_id", "chat_id"),  # SDD 4.1.7
    )

    feedback_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="关联问答ID")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="用户ID")
    feedback_type: Mapped[str] = mapped_column(String(20), nullable=False, comment="正确/错误/部分有误")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="", comment="反馈理由")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="反馈时间")


class ToolCallLog(Base):
    """工具调用日志表（SDD 8.3「所有 MCP 调用记录入库」/ 8.4：工具名、入参、出参、调用时间）。

    [对 SDD 4.1 的补充，2026-09-15，负责人 B] SDD 8.3 要求 MCP 调用全部入库，
    但 4.1 未给表结构，故补充本表（M2-7 基类写入，需群里同步确认）。
    """

    __tablename__ = "tool_call_log"
    __table_args__ = (
        Index("ix_tool_call_log_tool_name", "tool_name"),
        Index("ix_tool_call_log_created_at", "created_at"),
    )

    log_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    request_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="请求ID（贯穿调用链）")
    tool_name: Mapped[str] = mapped_column(String(50), nullable=False, comment="工具名（如 confluence）")
    user_role: Mapped[str] = mapped_column(String(20), nullable=False, default="", comment="调用者角色")
    user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="调用者用户ID（可空）")
    endpoint: Mapped[str] = mapped_column(String(20), nullable=False, default="", comment="所属端")
    args: Mapped[str] = mapped_column(Text, nullable=False, default="", comment="入参（JSON 文本，截断保存）")
    result_summary: Mapped[str] = mapped_column(Text, nullable=False, default="", comment="出参摘要（JSON 文本，截断保存）")
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="调用耗时（毫秒）")
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, comment="是否成功")
    error_code: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="失败时的全局错误码（SDD 5.3）")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="调用时间")


class UnauthorizedLog(Base):
    """越权尝试日志表（SDD 8.4：用户ID、角色、尝试访问资源、时间；不可删除，只归档）。

    [对 SDD 4.1 的补充，2026-09-15，负责人 B] 同上，M2-7 基类权限校验失败时写入，
    需群里同步确认。
    """

    __tablename__ = "unauthorized_log"
    __table_args__ = (
        Index("ix_unauthorized_log_created_at", "created_at"),
        Index("ix_unauthorized_log_resource_id", "resource_id"),
    )

    log_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    user_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="越权用户ID（可空）")
    user_role: Mapped[str] = mapped_column(String(20), nullable=False, comment="越权用户角色")
    resource_id: Mapped[str] = mapped_column(String(50), nullable=False, comment="尝试访问的资源标识（constants.RESOURCE_*）")
    endpoint: Mapped[str] = mapped_column(String(20), nullable=False, default="", comment="所属端")
    tool_name: Mapped[str] = mapped_column(String(50), nullable=False, default="", comment="越权时的工具名")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="越权时间")


# ================= 商城 C 侧 Demo 表（2026-09-15，负责人 C） =================
# 说明：SDD 4.1 未定义购物车/收货地址/消费者资料/订单模型，B 的 data/raw 也无对应数据；
# 本批 4 张表为 C 侧「订单+模拟支付+个人设置+地址管理」功能的 Demo 落库实现，
# 挂在与 B 相同的 SQLite（settings.db_path），复用 init_models() 幂等建表。
# 待 B 侧订单/会员体系就绪后，可将数据源切换为 B 的正式模型（见 docs/成员C-完成报告.md 待办）。


class ShopUserProfile(Base):
    """消费者个人资料表（C 侧 Demo，2026-09-15）。

    user_id 与 sys_user 对齐（登录 token 的 user_id）；仅消费者端使用。
    """

    __tablename__ = "shop_user_profile"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, comment="用户ID（=sys_user.user_id，登录 token 解析）")
    nickname: Mapped[str] = mapped_column(String(50), nullable=False, default="", comment="昵称")
    avatar_color: Mapped[str] = mapped_column(String(20), nullable=False, default="#1677ff", comment="头像底色（色值）")
    gender: Mapped[str] = mapped_column(String(10), nullable=False, default="保密", comment="性别：男/女/保密")
    birthday: Mapped[str] = mapped_column(String(20), nullable=False, default="", comment="生日（YYYY-MM-DD，可空）")
    bio: Mapped[str] = mapped_column(String(200), nullable=False, default="", comment="个人简介")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="创建时间")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="更新时间")


class ShopAddress(Base):
    """收货地址表（C 侧 Demo，2026-09-15）。"""

    __tablename__ = "shop_address"
    __table_args__ = (
        Index("ix_shop_address_user_id", "user_id"),
    )

    address_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="所属用户ID")
    receiver: Mapped[str] = mapped_column(String(50), nullable=False, comment="收货人")
    phone: Mapped[str] = mapped_column(String(20), nullable=False, comment="手机号")
    province: Mapped[str] = mapped_column(String(50), nullable=False, default="", comment="省份")
    city: Mapped[str] = mapped_column(String(50), nullable=False, default="", comment="城市")
    district: Mapped[str] = mapped_column(String(50), nullable=False, default="", comment="区县")
    detail: Mapped[str] = mapped_column(String(255), nullable=False, comment="详细地址")
    tag: Mapped[str] = mapped_column(String(20), nullable=False, default="", comment="标签（家/公司/学校）")
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否默认地址")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="创建时间")


class ShopOrder(Base):
    """订单主表（C 侧 Demo，2026-09-15）。

    状态机：pending（待支付）→ paid（已支付/待发货）；pending → cancelled（已取消）。
    收货信息为下单时地址快照（避免地址后续修改影响历史订单）。
    """

    __tablename__ = "shop_order"
    __table_args__ = (
        Index("ix_shop_order_user_id", "user_id"),
        Index("ix_shop_order_created_at", "created_at"),
    )

    order_id: Mapped[str] = mapped_column(String(32), primary_key=True, comment="业务单号（O+时间戳+随机）")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="下单用户ID")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", comment="状态：pending/paid/cancelled")
    total_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0, comment="订单总额（元）")
    item_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="商品总件数")
    receiver: Mapped[str] = mapped_column(String(50), nullable=False, default="", comment="收货人（下单时快照）")
    phone: Mapped[str] = mapped_column(String(20), nullable=False, default="", comment="收货手机号（快照）")
    address_text: Mapped[str] = mapped_column(String(255), nullable=False, default="", comment="完整收货地址（快照）")
    remark: Mapped[str] = mapped_column(String(255), nullable=False, default="", comment="买家备注")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="下单时间")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="支付时间（模拟支付）")
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="取消时间")


class ShopOrderItem(Base):
    """订单明细表（C 侧 Demo，2026-09-15）。

    商品为下单时快照（名称/单价/主图/规格），防止 B 侧商品数据后续调整影响历史订单。
    """

    __tablename__ = "shop_order_item"
    __table_args__ = (
        Index("ix_shop_order_item_order_id", "order_id"),
    )

    item_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    order_id: Mapped[str] = mapped_column(String(32), nullable=False, comment="所属订单号")
    goods_id: Mapped[str] = mapped_column(String(50), nullable=False, comment="商品ID（B 的 product_id，如 P0001）")
    name: Mapped[str] = mapped_column(String(255), nullable=False, comment="商品名称（快照）")
    price: Mapped[float] = mapped_column(Float, nullable=False, default=0, comment="下单单价（元，快照）")
    qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1, comment="数量")
    spec: Mapped[str] = mapped_column(String(100), nullable=False, default="", comment="规格（快照）")
    image_url: Mapped[str] = mapped_column(String(255), nullable=False, default="", comment="主图相对路径（快照，如 images/P0001.jpg）")


class ShopCouponClaim(Base):
    """消费者已领取优惠券表（C 侧 Demo，2026-09-18）。

    修复「优惠券领取仅前端标记」：领取落库（本表），下单时校验并抵扣。
    coupon_id 对应 B 的 data/raw 券批次（load_coupons()，仅生效中可领/可用）。
    同一用户对同一券仅可领一次（唯一约束）。
    """

    __tablename__ = "shop_coupon_claim"
    __table_args__ = (
        Index("ix_shop_coupon_claim_user_id", "user_id"),
        Index("ix_shop_coupon_claim_coupon_id", "coupon_id"),
    )

    claim_id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True, comment="主键，自增")
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="领取用户ID")
    coupon_id: Mapped[str] = mapped_column(String(50), nullable=False, comment="券ID（B 的 coupon_id，如 CP2026006）")
    claimed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, comment="领取时间")
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否已使用（一次性）")
