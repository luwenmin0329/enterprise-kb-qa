"""
数据库初始化脚本（M2-2）

用法（项目根目录执行）：
    python scripts/init_db.py            # 建表 + 写种子数据（幂等，可重复执行）
    python scripts/init_db.py --reset    # 先删表重建，再写种子数据（清空旧数据，慎用）

功能：
1. 按 src/db/models.py 建 SDD 4.1 的 6 张表（含 4.1.7 索引）
2. 种子数据：
   - 5 类角色（SDD 3.5.1）：allowed_resources 由 src/permissions/rbac.py 的
     RESOURCE_ROLE_MAP 反向推导，保证与 A 的权限映射单一事实来源，不重复维护
   - 10 个用户（SDD 4.1.7 Demo 数据量）：每角色 2 个，统一初始密码见 DEFAULT_PASSWORD，
     入库为 bcrypt 哈希（校验方式见 src/db/models.py 头部说明）

验证：脚本打印各表行数；可用 sqlite3 data/zhida.db ".tables" 复核。
"""
import argparse
import sys
from pathlib import Path

# 保证从项目根目录之外执行时也能 import src 包
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import bcrypt
from sqlalchemy import func, select

from src.config.constants import (
    ENDPOINT_CONSUMER,
    ENDPOINT_EMPLOYEE,
    RESOURCE_LIST,
    ROLE_ADMIN,
    ROLE_CONSUMER,
    ROLE_OPERATION,
    ROLE_SERVICE,
    ROLE_TRAINEE,
)
from src.db.models import Base, SysRole, SysUser
from src.db.session import get_database_url, get_engine, get_session_factory
from src.permissions.rbac import RESOURCE_ROLE_MAP

# Demo 统一初始密码（仅模拟数据，非敏感信息；生产必须改密）
DEFAULT_PASSWORD = "zhida123"

# 角色ID ↔ 角色简称（SDD 3.5.1 的 1~5）
ROLE_ID_MAP = {
    1: ROLE_CONSUMER,
    2: ROLE_SERVICE,
    3: ROLE_OPERATION,
    4: ROLE_TRAINEE,
    5: ROLE_ADMIN,
}

# 角色说明（SDD 3.5.1「可访问资源」列的概述）
ROLE_DESCRIPTION = {
    ROLE_CONSUMER: "消费者端用户，仅可访问公开规则与自己的订单",
    ROLE_SERVICE: "普通客服，可访问售后SOP、公开工单、券使用规则",
    ROLE_OPERATION: "运营人员，可访问活动规则、类目文档、商品资料、券配置、核销统计",
    ROLE_TRAINEE: "新入职员工，仅可访问培训手册、业务流程、基础知识",
    ROLE_ADMIN: "管理员，可访问全部资源",
}

# 10 个种子用户（SDD 4.1.7：Demo 用户 10 条，覆盖 5 类角色）
# (username, role_id, endpoint)
SEED_USERS = [
    ("consumer01", 1, ENDPOINT_CONSUMER),
    ("consumer02", 1, ENDPOINT_CONSUMER),
    ("service01", 2, ENDPOINT_EMPLOYEE),
    ("service02", 2, ENDPOINT_EMPLOYEE),
    ("operation01", 3, ENDPOINT_EMPLOYEE),
    ("operation02", 3, ENDPOINT_EMPLOYEE),
    ("trainee01", 4, ENDPOINT_EMPLOYEE),
    ("trainee02", 4, ENDPOINT_EMPLOYEE),
    ("admin01", 5, ENDPOINT_EMPLOYEE),
    ("admin02", 5, ENDPOINT_EMPLOYEE),
]


def role_allowed_resources(role_name: str) -> list[str]:
    """由 RESOURCE_ROLE_MAP（资源→角色集）反向推导某角色可访问的资源列表。

    单一事实来源：权限映射只在 src/permissions/rbac.py 维护一份，
    本函数生成 sys_role.allowed_resources，避免两处维护不一致。
    """
    return [res for res in RESOURCE_LIST if role_name in RESOURCE_ROLE_MAP.get(res, frozenset())]


def hash_password(plain: str) -> str:
    """bcrypt 哈希（$2b$ 格式），与 passlib.CryptContext(schemes=['bcrypt']) 兼容。"""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def seed_roles(session) -> int:
    """写入 5 类角色，已存在（按 role_id）则更新 allowed_resources/description，返回新增数。"""
    created = 0
    for role_id, role_name in ROLE_ID_MAP.items():
        existing = session.get(SysRole, role_id)
        if existing:
            # 幂等刷新：权限映射若有变更（管理员后台改过），以 rbac.py 为准同步
            existing.role_name = role_name
            existing.allowed_resources = role_allowed_resources(role_name)
            existing.description = ROLE_DESCRIPTION[role_name]
            continue
        session.add(SysRole(
            role_id=role_id,
            role_name=role_name,
            allowed_resources=role_allowed_resources(role_name),
            description=ROLE_DESCRIPTION[role_name],
        ))
        created += 1
    session.flush()
    return created


def seed_users(session) -> int:
    """写入 10 个用户，username 已存在则跳过，返回新增数。"""
    created = 0
    password_hash = hash_password(DEFAULT_PASSWORD)  # 同一初始密码只哈希一次，省时间
    for username, role_id, endpoint in SEED_USERS:
        existing = session.scalar(select(SysUser).where(SysUser.username == username))
        if existing:
            continue
        session.add(SysUser(
            username=username,
            password_hash=password_hash,
            role_id=role_id,
            endpoint=endpoint,
        ))
        created += 1
    session.flush()
    return created


def print_summary(session) -> None:
    """打印各表行数，作为初始化结果核验。"""
    print("\n── 数据库概览 ──")
    for model in (SysRole, SysUser):
        count = session.scalar(select(func.count()).select_from(model))
        print(f"  {model.__tablename__:<16} {count} 行")
    print(f"\n种子账号（初始密码统一为 {DEFAULT_PASSWORD}）：")
    for username, role_id, endpoint in SEED_USERS:
        print(f"  {username:<12} 角色={ROLE_ID_MAP[role_id]:<4} 端={endpoint}")


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化知答 Demo 数据库（建表 + 种子数据）")
    parser.add_argument("--reset", action="store_true", help="先删除全部表再重建（清空旧数据，慎用）")
    args = parser.parse_args()

    url = get_database_url()
    # 打印时隐藏 PostgreSQL 密码（sqlite 路径无敏感信息，直接显示）
    print(f"数据库: {url.rsplit('@', 1)[-1] if '@' in url else url}")
    engine = get_engine()

    if args.reset:
        print("--reset：删除全部表…")
        Base.metadata.drop_all(engine)

    print("建表（已存在则跳过）…")
    Base.metadata.create_all(engine)

    session = get_session_factory()()
    try:
        roles_created = seed_roles(session)
        users_created = seed_users(session)
        session.commit()
    except Exception:
        session.rollback()
        raise

    print(f"种子数据：角色新增 {roles_created} 条，用户新增 {users_created} 条（已存在则跳过）")
    print_summary(session)
    session.close()
    print("\n初始化完成 ✅")


if __name__ == "__main__":
    main()
