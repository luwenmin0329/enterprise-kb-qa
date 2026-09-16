# 测试包（SDD 14.1：tests/）
import os
import sys

# 保证从项目根目录可导入 src（无论 pytest 从何处启动）
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)


# ---------- 测试辅助 ----------

def login(client, username: str, password: str = "123456") -> str:
    """登录并返回 token"""
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200
    body = res.json()
    assert body["code"] == 0
    return body["data"]["token"]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def assert_envelope(body: dict, code: int = 0):
    """校验统一返回格式（SDD 5.2：code/message/data/trace_id 四要素）"""
    assert set(body.keys()) == {"code", "message", "data", "trace_id"}
    assert body["code"] == code
    assert isinstance(body["trace_id"], str) and body["trace_id"]
