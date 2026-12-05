# -*- coding: utf-8 -*-
"""管理后台接口（SDD 5.2.4 / 5.2.5 / 5.2.7 / 9.1）：
知识库管理 / 权限管理 / 后台统计 / 日志查询。全部要求管理员身份。

TODO(联调)：
- 知识库上传/更新/失效：元数据落 B 的 knowledge_meta 表；切片+向量化走 A 的 rag 模块。
- 角色权限：改调 A 的 src/permissions/rbac.py。
- 统计与日志：改查 B 的 chat_history / user_feedback / 日志表。
"""
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile

from .. import demo_data as dd
from .. import demo_engine
from ..response import ApiException, ok
from ..schemas.admin import KnowledgeInvalidateRequest, RoleUpdateRequest
from .auth import require_admin

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


# ---------- 知识库管理（SDD 5.2.4） ----------

@router.post("/knowledge/upload", summary="上传文档")
async def knowledge_upload(
    file: UploadFile = File(..., description="文档文件(txt/md)"),
    allowed_roles: str = Form("管理员", description="允许角色，逗号分隔"),
    endpoint: str = Form("employee", description="所属端 consumer/employee"),
    admin: dict = Depends(require_admin),
):
    """上传文档：Demo 仅登记元数据，切片+向量化留待 A 的 rag 模块（M4-6 依赖 M2-1）"""
    content = (await file.read()).decode("utf-8", errors="replace")
    doc_id = f"doc_{dd.next_id('doc_seq'):03d}"
    roles = [r.strip() for r in allowed_roles.split(",") if r.strip()]
    dd.DOCS.append({
        "doc_id": doc_id, "title": file.filename, "source": "confluence://uploaded",
        "version": "v1.0", "allowed_roles": roles, "endpoint": endpoint,
        "is_active": True, "created_at": demo_engine._now(), "updated_at": demo_engine._now(),
    })
    dd.DOC_CONTENTS[doc_id] = content
    # TODO(联调): 调 A 的 chunker + embedding + vector_store 入库；元数据写 B 的 knowledge_meta
    return ok({"doc_id": doc_id, "status": "uploaded"})


@router.put("/knowledge/update", summary="更新文档")
async def knowledge_update(
    doc_id: str = Form(..., description="文档ID"),
    file: UploadFile = File(..., description="新文档内容"),
    admin: dict = Depends(require_admin),
):
    """更新文档：Demo 仅替换内容并升版本；TODO(联调): 增量向量化（A）+ 落库（B）"""
    doc = next((d for d in dd.DOCS if d["doc_id"] == doc_id), None)
    if doc is None:
        raise ApiException(code=5002, message=f"文档不存在：{doc_id}", http_status=404)
    content = (await file.read()).decode("utf-8", errors="replace")
    dd.DOC_CONTENTS[doc_id] = content
    doc["updated_at"] = demo_engine._now()
    return ok({"doc_id": doc_id, "status": "updated"})


@router.put("/knowledge/invalidate", summary="失效文档")
def knowledge_invalidate(req: KnowledgeInvalidateRequest, admin: dict = Depends(require_admin)):
    """标记文档失效：检索时自动排除（SDD 3.6 / 12.5）"""
    doc = next((d for d in dd.DOCS if d["doc_id"] == req.doc_id), None)
    if doc is None:
        raise ApiException(code=5002, message=f"文档不存在：{req.doc_id}", http_status=404)
    doc["is_active"] = False
    return ok({"doc_id": req.doc_id, "status": "invalidated"})


@router.get("/knowledge/list", summary="文档列表")
def knowledge_list(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    admin: dict = Depends(require_admin),
):
    """文档列表（分页，SDD 5.2.4）"""
    total = len(dd.DOCS)
    start = (page - 1) * size
    docs = dd.DOCS[start:start + size]
    return ok({"doc_list": docs, "total": total, "page": page, "size": size})


# ---------- 权限管理（SDD 5.2.5） ----------

@router.get("/role/list", summary="角色列表")
def role_list(admin: dict = Depends(require_admin)):
    """角色列表（含 allowed_resources）"""
    return ok({"role_list": dd.ROLES})


@router.put("/role/update", summary="更新角色权限")
def role_update(req: RoleUpdateRequest, admin: dict = Depends(require_admin)):
    """更新角色-资源映射：写内存并记录变更日志（SDD 3.5.4 步骤3/4）"""
    role = next((r for r in dd.ROLES if r["role_id"] == req.role_id), None)
    if role is None:
        raise ApiException(code=5002, message=f"角色不存在：{req.role_id}", http_status=404)
    # 合法性校验（SDD 3.5.4 步骤2：防止管理员误操作，资源必须在矩阵内）
    unknown = [r for r in req.allowed_resources if r not in dd.RESOURCE_MATRIX]
    if unknown:
        raise ApiException(code=1001, message=f"未知资源标识：{unknown}", http_status=400)
    role["allowed_resources"] = req.allowed_resources
    dd.ADMIN_LOGS.append({
        "user_id": str(admin.get("user_id")), "action": "role_update",
        "detail": f"role_id={req.role_id} → {req.allowed_resources}", "timestamp": demo_engine._now(),
    })
    return ok({"status": "updated"})


# ---------- 后台统计（SDD 5.2.7 / 3.7.3） ----------

@router.get("/stats/overview", summary="统计概览")
def stats_overview(
    date_range: str = Query("7d", description="时间范围 7d/30d/90d"),
    admin: dict = Depends(require_admin),
):
    """统计概览：问答总量 / 置信度分布 / 差评数"""
    return ok(demo_engine.stats_overview(date_range))


@router.get("/stats/top_questions", summary="高频问题")
def stats_top_questions(
    date_range: str = Query("7d"),
    top_n: int = Query(10, ge=1, le=50),
    admin: dict = Depends(require_admin),
):
    """高频问题 TOP-N"""
    return ok({"question_list": demo_engine.stats_top_questions(top_n)})


@router.get("/stats/tool_usage", summary="工具调用统计")
def stats_tool_usage(
    date_range: str = Query("7d"),
    admin: dict = Depends(require_admin),
):
    """工具调用统计"""
    return ok({"tool_stats": demo_engine.stats_tool_usage()})


# ---------- 日志查询（SDD 5.2.7） ----------

@router.get("/logs", summary="日志查询")
def logs(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    filters: str = Query("", description="日志类型过滤，逗号分隔：chat/unauthorized/admin"),
    admin: dict = Depends(require_admin),
):
    """日志查询：问答日志 / 越权日志 / 管理日志（SDD 8.4；TODO(联调): 落 B 的日志表）"""
    all_logs: List[Dict[str, Any]] = []
    types = {t.strip() for t in filters.split(",") if t.strip()}
    if not types or "chat" in types:
        all_logs += [{"log_type": "chat", **c} for c in dd.CHAT_LOGS]
    if not types or "unauthorized" in types:
        all_logs += [{"log_type": "unauthorized", **c} for c in dd.UNAUTHORIZED_LOGS]
    if not types or "admin" in types:
        all_logs += [{"log_type": "admin", **c} for c in dd.ADMIN_LOGS]
    all_logs.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    total = len(all_logs)
    start = (page - 1) * size
    return ok({"log_list": all_logs[start:start + size], "total": total, "page": page, "size": size})



# ---------- C 扩展（2026-09-20）：商城管理 ----------
from src.mcp_tools._data import load_products, load_coupons
from src.db.session import get_db
from src.db.models import ShopOrder, ShopOrderItem, ShopCouponClaim


@router.get("/product/list", summary="商品列表（管理）")
def admin_product_list(admin: dict = Depends(require_admin)):
    return ok({"total": len(load_products()), "items": load_products()})


@router.post("/product/add", summary="新增商品（管理）")
def admin_product_add(payload: Dict[str, Any], admin: dict = Depends(require_admin)):
    import json as _json
    pid = str(payload.get("product_id", "")).strip()
    if not pid:
        raise ApiException(code=1001, message="product_id 不能为空", http_status=400)
    products = load_products()
    if any(p["product_id"] == pid for p in products):
        raise ApiException(code=1001, message="商品ID已存在", http_status=400)
    new_p = {
        "product_id": pid,
        "name": payload.get("name", pid),
        "price": float(payload.get("price", 0)),
        "category": payload.get("category", ""),
        "spec": payload.get("spec", ""),
        "image_url": payload.get("image_url", ""),
        "stock": int(payload.get("stock", 100)),
        "description": payload.get("description", ""),
    }
    products.append(new_p)
    path = "data/raw/products/products.json"
    with open(path, "w", encoding="utf-8") as f:
        _json.dump(products, f, ensure_ascii=False, indent=2)
    return ok(new_p)


@router.get("/coupon/list", summary="优惠券列表（管理）")
def admin_coupon_list(admin: dict = Depends(require_admin)):
    return ok({"total": len(load_coupons()), "items": load_coupons()})


@router.post("/coupon/add", summary="新增优惠券（管理）")
def admin_coupon_add(payload: Dict[str, Any], admin: dict = Depends(require_admin)):
    import json as _json
    cid = str(payload.get("coupon_id", "")).strip()
    if not cid:
        raise ApiException(code=1001, message="coupon_id 不能为空", http_status=400)
    coupons = load_coupons()
    if any(c.get("coupon_id") == cid for c in coupons):
        raise ApiException(code=1001, message="券ID已存在", http_status=400)
    new_c = {
        "coupon_id": cid,
        "coupon_name": payload.get("coupon_name", cid),
        "type": payload.get("type", "满减"),
        "threshold": float(payload.get("threshold", 0)),
        "discount": float(payload.get("discount", 0)),
        "scope": payload.get("scope", "全场"),
        "status": "生效中",
    }
    coupons.append(new_c)
    path = "data/raw/products/coupons.json"
    with open(path, "w", encoding="utf-8") as f:
        _json.dump(coupons, f, ensure_ascii=False, indent=2)
    return ok(new_c)


@router.get("/order/list", summary="全部订单（管理）")
def admin_order_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    admin: dict = Depends(require_admin),
):
    """管理员查看全部订单（含用户信息）。"""
    with get_db() as session:
        q = session.query(ShopOrder)
        total = q.count()
        rows = (q.order_by(ShopOrder.created_at.desc())
                .offset((page - 1) * page_size).limit(page_size).all())
        order_ids = [o.order_id for o in rows]
        items_map = {}
        if order_ids:
            for it in session.query(ShopOrderItem).filter(ShopOrderItem.order_id.in_(order_ids)).all():
                items_map.setdefault(it.order_id, []).append({
                    "goods_id": it.goods_id, "name": it.name,
                    "price": it.price, "qty": it.qty,
                })
        users = {u["user_id"]: u for u in dd.USERS}
        status_map = {"pending": "待支付", "paid": "已支付", "cancelled": "已取消"}
        items = []
        for o in rows:
            u = users.get(o.user_id, {})
            items.append({
                "order_id": o.order_id,
                "user_id": o.user_id,
                "username": u.get("username", str(o.user_id)),
                "consumer_id": u.get("consumer_id", ""),
                "status": o.status,
                "status_text": status_map.get(o.status, o.status),
                "total_amount": o.total_amount,
                "item_count": o.item_count,
                "receiver": o.receiver,
                "address_text": o.address_text,
                "remark": o.remark,
                "created_at": o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else "",
                "items": items_map.get(o.order_id, []),
            })
    return ok({"total": total, "page": page, "page_size": page_size, "items": items})



# ---------- C 扩展（2026-09-20）：用户管理 CRUD ----------
from ..security import hash_password


@router.get("/user/list", summary="用户列表（管理）")
def admin_user_list(admin: dict = Depends(require_admin)):
    """列出所有用户（不返回密码 hash）。"""
    items = []
    for u in dd.USERS:
        items.append({
            "user_id": u["user_id"],
            "username": u["username"],
            "role_id": u.get("role_id"),
            "role_name": u.get("role_name", ""),
            "endpoint": u.get("endpoint", ""),
            "consumer_id": u.get("consumer_id", ""),
        })
    return ok({"total": len(items), "items": items})


@router.post("/user/add", summary="新增用户")
def admin_user_add(payload: Dict[str, Any], admin: dict = Depends(require_admin)):
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", "")).strip()
    role_id = int(payload.get("role_id", 0) or 0)
    if not username or not password:
        raise ApiException(code=1001, message="用户名和密码不能为空", http_status=400)
    if any(u["username"] == username for u in dd.USERS):
        raise ApiException(code=1001, message="用户名已存在", http_status=400)
    role = next((r for r in dd.ROLES if r["role_id"] == role_id), None)
    if role is None:
        raise ApiException(code=1001, message="角色不存在", http_status=400)
    new_id = max(u["user_id"] for u in dd.USERS) + 1
    new_user = {
        "user_id": new_id,
        "username": username,
        "role_id": role_id,
        "role_name": role["role_name"],
        "endpoint": role["endpoint"],
    }
    if role_id == 1:  # 消费者分配 consumer_id
        new_user["consumer_id"] = f"cons_{new_id:03d}"
    new_user["password_hash"] = hash_password(password)
    dd.USERS.append(new_user)
    return ok({"user_id": new_id, "username": username, "role_name": role["role_name"]})


@router.put("/user/update/{user_id}", summary="修改用户（密码/角色）")
def admin_user_update(user_id: int, payload: Dict[str, Any], admin: dict = Depends(require_admin)):
    u = next((x for x in dd.USERS if x["user_id"] == user_id), None)
    if u is None:
        raise ApiException(code=1004, message="用户不存在", http_status=404)
    new_pwd = str(payload.get("password", "") or "").strip()
    new_role = payload.get("role_id")
    if new_pwd:
        u["password_hash"] = hash_password(new_pwd)
    if new_role is not None:
        role = next((r for r in dd.ROLES if r["role_id"] == int(new_role)), None)
        if role is None:
            raise ApiException(code=1001, message="角色不存在", http_status=400)
        u["role_id"] = role["role_id"]
        u["role_name"] = role["role_name"]
        u["endpoint"] = role["endpoint"]
    return ok({"user_id": user_id, "username": u["username"]})


@router.delete("/user/delete/{user_id}", summary="删除用户")
def admin_user_delete(user_id: int, admin: dict = Depends(require_admin)):
    me = admin.get("user_id") or admin.get("id")
    if user_id == me:
        raise ApiException(code=1001, message="不能删除当前登录账户", http_status=400)
    admins = [u for u in dd.USERS if u.get("role_name") == "管理员"]
    target = next((u for u in dd.USERS if u["user_id"] == user_id), None)
    if target is None:
        raise ApiException(code=1004, message="用户不存在", http_status=404)
    if target.get("role_name") == "管理员" and len(admins) <= 1:
        raise ApiException(code=1001, message="不能删除最后一个管理员", http_status=400)
    dd.USERS.remove(target)
    return ok({"deleted": user_id})



# ---------- C 扩展：商品/券编辑删除 + 订单操作 ----------
import json as _json


@router.put("/product/update/{product_id}", summary="编辑商品")
def admin_product_update(product_id: str, payload: Dict[str, Any], admin: dict = Depends(require_admin)):
    products = load_products()
    p = next((x for x in products if x["product_id"] == product_id), None)
    if p is None:
        raise ApiException(code=1004, message="商品不存在", http_status=404)
    for k in ("name", "category", "spec", "image_url", "description"):
        if k in payload:
            p[k] = payload[k]
    if "price" in payload:
        p["price"] = float(payload["price"])
    if "stock" in payload:
        p["stock"] = int(payload["stock"])
    with open("data/raw/products/products.json", "w", encoding="utf-8") as f:
        _json.dump(products, f, ensure_ascii=False, indent=2)
    return ok(p)


@router.delete("/product/delete/{product_id}", summary="删除商品")
def admin_product_delete(product_id: str, admin: dict = Depends(require_admin)):
    products = load_products()
    products = [x for x in products if x["product_id"] != product_id]
    with open("data/raw/products/products.json", "w", encoding="utf-8") as f:
        _json.dump(products, f, ensure_ascii=False, indent=2)
    return ok({"deleted": product_id})


@router.put("/coupon/update/{coupon_id}", summary="编辑优惠券")
def admin_coupon_update(coupon_id: str, payload: Dict[str, Any], admin: dict = Depends(require_admin)):
    coupons = load_coupons()
    c = next((x for x in coupons if x.get("coupon_id") == coupon_id), None)
    if c is None:
        raise ApiException(code=1004, message="券不存在", http_status=404)
    for k in ("coupon_name", "type", "scope", "status"):
        if k in payload:
            c[k] = payload[k]
    if "threshold" in payload:
        c["threshold"] = float(payload["threshold"])
    if "discount" in payload:
        c["discount"] = float(payload["discount"])
    with open("data/raw/products/coupons.json", "w", encoding="utf-8") as f:
        _json.dump(coupons, f, ensure_ascii=False, indent=2)
    return ok(c)


@router.delete("/coupon/delete/{coupon_id}", summary="删除优惠券")
def admin_coupon_delete(coupon_id: str, admin: dict = Depends(require_admin)):
    coupons = load_coupons()
    coupons = [x for x in coupons if x.get("coupon_id") != coupon_id]
    with open("data/raw/products/coupons.json", "w", encoding="utf-8") as f:
        _json.dump(coupons, f, ensure_ascii=False, indent=2)
    return ok({"deleted": coupon_id})


@router.put("/order/status/{order_id}", summary="修改订单状态")
def admin_order_status(order_id: str, payload: Dict[str, Any], admin: dict = Depends(require_admin)):
    new_status = str(payload.get("status", ""))
    if new_status not in ("pending", "paid", "cancelled"):
        raise ApiException(code=1001, message="状态无效", http_status=400)
    from src.db.models import ShopOrder
    from src.db.session import get_db
    with get_db() as session:
        o = session.query(ShopOrder).filter(ShopOrder.order_id == order_id).first()
        if o is None:
            raise ApiException(code=1004, message="订单不存在", http_status=404)
        o.status = new_status
        session.commit()
    return ok({"order_id": order_id, "status": new_status})


@router.delete("/order/delete/{order_id}", summary="删除订单")
def admin_order_delete(order_id: str, admin: dict = Depends(require_admin)):
    from src.db.models import ShopOrder, ShopOrderItem
    from src.db.session import get_db
    with get_db() as session:
        o = session.query(ShopOrder).filter(ShopOrder.order_id == order_id).first()
        if o is None:
            raise ApiException(code=1004, message="订单不存在", http_status=404)
        session.query(ShopOrderItem).filter(ShopOrderItem.order_id == order_id).delete()
        session.delete(o)
        session.commit()
    return ok({"deleted": order_id})



# ---------- C 扩展（2026-09-20）：知识库文件浏览 + 重建索引 ----------
import os as _os
import glob as _glob

_CONFLUENCE_DIR = "data/raw/confluence"


@router.get("/knowledge/files", summary="知识库文件列表（扫描目录）")
def admin_knowledge_files(admin: dict = Depends(require_admin)):
    """扫描 confluence 目录，列出所有 md 文件。"""
    files = []
    for sub in sorted(_os.listdir(_CONFLUENCE_DIR)):
        sub_path = _os.path.join(_CONFLUENCE_DIR, sub)
        if not _os.path.isdir(sub_path):
            continue
        for f in sorted(_glob.glob(_os.path.join(sub_path, "*.md"))):
            stat = _os.stat(f)
            files.append({
                "path": f,
                "name": _os.path.basename(f),
                "category": sub,
                "size": stat.st_size,
                "mtime": _os.path.getmtime(f),
            })
    return ok({"total": len(files), "items": files})


@router.get("/knowledge/file-content", summary="查看文档内容")
def admin_knowledge_content(path: str = Query(...), admin: dict = Depends(require_admin)):
    """读取 md 文件内容（限制在 confluence 目录内，防路径穿越）。"""
    full = _os.path.abspath(path)
    base = _os.path.abspath(_CONFLUENCE_DIR)
    if not full.startswith(base):
        raise ApiException(code=1001, message="非法路径", http_status=400)
    if not _os.path.isfile(full):
        raise ApiException(code=1004, message="文件不存在", http_status=404)
    with open(full, encoding="utf-8") as f:
        content = f.read()
    return ok({"path": full, "content": content})


@router.post("/knowledge/rebuild", summary="重建向量索引")
def admin_knowledge_rebuild(admin: dict = Depends(require_admin)):
    """重新加载所有 confluence 文档并重建 FAISS 向量索引。"""
    try:
        from src.mcp_tools._data import load_confluence_docs
        from src.rag.pipeline import ingest_documents
        from src.rag.retriever import reload_retriever
        from src.rag.vector_store import VectorStore
        from src.config.settings import settings
        # B 的加载器带模块级 lru_cache：重建前必须清缓存，确保读到磁盘上的最新内容
        load_confluence_docs.cache_clear()
        docs = load_confluence_docs()
        store = ingest_documents(docs, store=VectorStore())
        store.save(settings.vector_store_path)
        # 刷新进程内检索单例（向量库 + BM25 语料），不重启服务即生效
        reload_retriever()
        return ok({"docs": len(docs), "chunks": store.size(), "status": "rebuilt"})
    except Exception as e:
        raise ApiException(code=5000, message=f"重建失败: {e}", http_status=500)
