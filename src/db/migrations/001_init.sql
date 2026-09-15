-- ============================================================
-- 001_init.sql — 初始化建表 SQL（M2-1）
-- 对应文档：SDD 4.1 表结构 / 4.1.7 索引设计
--
-- 说明：
--   * Demo 阶段（SQLite）不需要手工执行本文件，
--     运行 `python scripts/init_db.py` 由 SQLAlchemy create_all 建表，
--     两者结构等价，模型以 src/db/models.py 为唯一权威。
--   * 本文件为生产 PostgreSQL（14+）建表参考脚本。
-- ============================================================

-- 4.1.2 角色表
CREATE TABLE IF NOT EXISTS sys_role (
    role_id           INT PRIMARY KEY,
    role_name         VARCHAR(50)  NOT NULL,
    allowed_resources JSON         NOT NULL DEFAULT '[]',
    description       VARCHAR(255) NOT NULL DEFAULT ''
);

-- 4.1.1 用户表
CREATE TABLE IF NOT EXISTS sys_user (
    user_id       BIGSERIAL PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role_id       INT          NOT NULL REFERENCES sys_role(role_id),
    endpoint      VARCHAR(20)  NOT NULL,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_sys_user_role_id ON sys_user (role_id);

-- 4.1.3 知识库文档元数据表
CREATE TABLE IF NOT EXISTS knowledge_meta (
    doc_id        VARCHAR(50) PRIMARY KEY,
    title         VARCHAR(255) NOT NULL,
    source        VARCHAR(255) NOT NULL,
    version       VARCHAR(20)  NOT NULL DEFAULT 'v1.0',
    allowed_roles JSON         NOT NULL DEFAULT '[]',
    endpoint      VARCHAR(20)  NOT NULL,
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_knowledge_meta_endpoint  ON knowledge_meta (endpoint);
CREATE INDEX IF NOT EXISTS ix_knowledge_meta_is_active ON knowledge_meta (is_active);

-- 4.1.4 工单元数据表（工单数据双写：本表 + data/raw/tickets/ JSON）
CREATE TABLE IF NOT EXISTS work_order_meta (
    ticket_id     VARCHAR(50) PRIMARY KEY,
    dispute_type  VARCHAR(50) NOT NULL,
    description   TEXT        NOT NULL DEFAULT '',
    solution      TEXT        NOT NULL DEFAULT '',
    result        VARCHAR(50) NOT NULL DEFAULT '',
    allowed_roles JSON        NOT NULL DEFAULT '[]',
    created_at    TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_work_order_meta_dispute_type ON work_order_meta (dispute_type);

-- 4.1.5 对话历史表（兼问答日志，SDD 3.7.2）
CREATE TABLE IF NOT EXISTS chat_history (
    chat_id        BIGSERIAL PRIMARY KEY,
    user_id        BIGINT      NOT NULL,
    user_role      VARCHAR(20) NOT NULL,
    endpoint       VARCHAR(20) NOT NULL,
    session_id     VARCHAR(50) NOT NULL,
    query          TEXT        NOT NULL,
    answer         TEXT        NOT NULL DEFAULT '',
    confidence     FLOAT       NOT NULL DEFAULT 0,
    reference_list JSON        NOT NULL DEFAULT '[]',
    tools_called   JSON        NOT NULL DEFAULT '[]',
    created_at     TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_chat_history_user_id    ON chat_history (user_id);
CREATE INDEX IF NOT EXISTS ix_chat_history_created_at ON chat_history (created_at);

-- 4.1.6 用户反馈表
CREATE TABLE IF NOT EXISTS user_feedback (
    feedback_id   BIGSERIAL PRIMARY KEY,
    chat_id       BIGINT      NOT NULL,
    user_id       BIGINT      NOT NULL,
    feedback_type VARCHAR(20) NOT NULL,  -- 正确/错误/部分有误
    reason        TEXT        NOT NULL DEFAULT '',
    created_at    TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_user_feedback_chat_id ON user_feedback (chat_id);

-- ============================================================
-- 种子数据：5 类角色（SDD 3.5.1；allowed_resources 与
-- src/permissions/rbac.py 的 RESOURCE_ROLE_MAP 互为反向视图，
-- Demo 由 scripts/init_db.py 自动写入，此处为生产参考）
-- ============================================================
INSERT INTO sys_role (role_id, role_name, allowed_resources, description) VALUES
    (1, '消费者', '["consumer_public"]', '消费者端用户，仅可访问公开规则与自己的订单'),
    (2, '客服',   '["after_sales_sop","coupon_rules","ticket_public"]', '普通客服，可访问售后SOP、公开工单、券使用规则'),
    (3, '运营',   '["platform_rules","coupon_rules","coupon_config","product_data","redemption_stats"]', '运营人员，可访问活动规则、类目文档、商品资料、券配置、核销统计'),
    (4, '新人',   '["after_sales_sop","platform_rules","coupon_rules","training_manual"]', '新入职员工，仅可访问培训手册、业务流程、基础知识'),
    (5, '管理员', '["after_sales_sop","platform_rules","coupon_rules","coupon_config","ticket_public","ticket_sensitive","operation_review","training_manual","product_data","redemption_stats","consumer_public"]', '管理员，可访问全部资源')
ON CONFLICT (role_id) DO NOTHING;
