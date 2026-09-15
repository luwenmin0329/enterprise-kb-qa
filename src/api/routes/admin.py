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
