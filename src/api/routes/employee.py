# -*- coding: utf-8 -*-
"""员工端接口（SDD 5.2.3）：/api/employee/chat、/api/employee/history

2026-09-16（A 联调约定）：chat 路由读 settings.use_real_agent——
true 时走 A 的 Agent（dispatch，async），异常降级 demo_engine；
false 时走 demo_engine 规则实现。history 仍用 demo_engine（TODO(联调): 改查 B 的 chat_history 表）。
"""
import json
import logging
from typing import Optional

from fastapi import APIRouter, Body, Depends, Header, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import demo_engine
from ..response import ApiException, ok
from ..schemas.chat import EmployeeChatRequest, EmployeeChatResult, HistoryItem
from .auth import get_current_user, get_current_user_optional
from src.agents.employee_agent import dispatch, run_employee_agent_stream
from src.config.settings import settings

logger = logging.getLogger("api.employee")

router = APIRouter(prefix="/api/employee", tags=["员工端"])


def _sse(obj: dict) -> str:
    """SSE 数据帧（契约 docs/stream-contract.md）"""
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


class HumanReplyRequest(BaseModel):
    """员工回复消费者（转人工会话）"""
    session_id: str = Field(..., min_length=1, max_length=64)
    text: str = Field(..., min_length=1, max_length=500)


class HumanEndRequest(BaseModel):
    """员工结束转人工会话（2026-09-17）"""
    session_id: str = Field(..., min_length=1, max_length=64)


@router.post("/chat", summary="员工问答")
async def chat(req: EmployeeChatRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    """员工问答（A 联调约定，2026-09-16）：

    settings.use_real_agent=true → 走 A 的总调度 Agent（dispatch，async）；异常降级 demo_engine。
    settings.use_real_agent=false → demo_engine 规则实现。
    返回：answer / reference_list / confidence / tools_called(List[str]) / chat_id（SDD 5.2.3）。
    权限：user_role 以 body 为准（SDD 契约），若有 token 则用 token 中的 username 记录日志。
    """
    # 日志身份统一用 username（token 存于 payload.sub；与种子历史数据一致，保证历史按员工隔离可匹配）
    user_id = str(user.get("sub")) if user else f"demo_{req.user_role}"
    # 数值 user_id（JWT user_id claim）：越权/工具日志用；无 token 时为空
    audit_user_id = user.get("user_id") if user else None
    if req.user_role not in ("客服", "运营", "新人", "管理员"):
        raise ApiException(code=1001, message=f"未知角色：{req.user_role}", http_status=400)

    if settings.use_real_agent:
        try:
            final = await dispatch(
                req.query,
                user_role=req.user_role,
                session_id=req.session_id,
                user_id=audit_user_id,
            )
            answer = str(final.get("answer") or "未能识别问题类型，请选择：售后纠纷 / 运营规则 / 新人培训。")
            reference_list = final.get("reference_list") or []
            confidence = float(final.get("confidence") or 0.0)
            # A 注意事项：tools_called 为结构化记录（dict 列表），SDD 契约 List[str] → 取 tool 名
            tools_called = final.get("tools_called") or []
            tools_called = [
                t.get("tool") if isinstance(t, dict) else str(t)
                for t in tools_called
            ]
            # chat_id 是返回契约必填（供反馈闭环关联），agent 不落库 → 路由层补
            chat_id = demo_engine._log_chat(
                user_id, req.user_role, "employee", req.session_id,
                req.query, answer, confidence, reference_list, tools_called,
            )
            return ok(EmployeeChatResult(
                answer=answer, reference_list=reference_list,
                confidence=confidence, tools_called=tools_called, chat_id=chat_id,
            ).model_dump())
        except Exception as e:
            logger.warning("Agent 失败，降级 demo_engine: %s", e)

    # demo_engine 内部用 asyncio.run 同步包装 B 的 MCP 工具，在 async 路由的事件循环中会冲突，
    # 故降级/默认调用放入线程池执行（线程拥有独立事件循环）。
    result = await run_in_threadpool(
        demo_engine.employee_chat, req.query, req.user_role, req.session_id, user_id=user_id,
    )
    return ok(EmployeeChatResult(**result).model_dump())


@router.post("/chat/stream", summary="员工问答（流式 SSE）")
async def chat_stream(req: EmployeeChatRequest, user: Optional[dict] = Depends(get_current_user_optional)):
    """员工流式问答（2026-09-20，契约 docs/stream-contract.md）。

    settings.use_real_agent=true → 走 A 的 run_employee_agent_stream 事件流
    （status/token/done/error，SSE 逐字输出）；异常降级同步结果。
    use_real_agent=false → demo_engine 同步结果（单 token 全量 + done，前端无需分支）。
    done 时补 chat_id（agent 不落库，路由层落库取回 chat_id）。
    """
    user_id = str(user.get("sub")) if user else f"demo_{req.user_role}"
    audit_user_id = user.get("user_id") if user else None  # 数值 user_id：越权/工具日志用
    if req.user_role not in ("客服", "运营", "新人", "管理员"):
        raise ApiException(code=1001, message=f"未知角色：{req.user_role}", http_status=400)

    async def event_source():
        collected = ""  # C 兜底：累加 token，done 时检查空回答
        if settings.use_real_agent:
            try:
                async for event in run_employee_agent_stream(
                    req.query,
                    user_role=req.user_role,
                    session_id=req.session_id,
                    user_id=audit_user_id,
                ):
                    if event.get("type") == "token":
                        collected += event.get("content", "") or ""
                    if event.get("type") == "done":
                        st = event.get("state") or {}
                        # C 兜底：token 累加为空但 state.answer 有值 → 补发一个 token
                        if not collected and st.get("answer"):
                            yield _sse({"type": "token", "content": st["answer"]})
                            collected = st["answer"]
                        # C 兜底：answer 全空 → 补默认话术，避免前端空白
                        if not collected:
                            fallback = "抱歉，这个问题我暂时没有查到相关资料，建议您转人工客服或换个问法试试。"
                            yield _sse({"type": "token", "content": fallback})
                            collected = fallback
                            st["answer"] = fallback
                            st["confidence"] = st.get("confidence") or 0.0
                        else:
                            st["answer"] = collected  # 写回累加结果，保证日志/前端一致
                        answer = collected
                        tools = st.get("tools_called") or []
                        tools_str = [
                            t.get("tool") if isinstance(t, dict) else str(t)
                            for t in tools
                        ]
                        st["tools_called"] = tools_str  # 与同步版契约一致（List[str]）
                        chat_id = demo_engine._log_chat(
                            user_id, req.user_role, "employee", req.session_id,
                            req.query, answer, float(st.get("confidence") or 0.0),
                            st.get("reference_list") or [], tools_str,
                        )
                        st["chat_id"] = chat_id
                    yield _sse(event)
                # C 兜底：循环结束但 collected 仍为空（Agent 未发 done 事件）→ 补 fallback + done
                if not collected.strip():
                    fallback = "抱歉，这个问题我暂时没有查到相关资料，建议您换个问法或转人工客服。"
                    yield _sse({"type": "token", "content": fallback})
                    collected = fallback
                    chat_id = demo_engine._log_chat(
                        user_id, req.user_role, "employee", req.session_id,
                        req.query, fallback, 0.0, [], [],
                    )
                    yield _sse({"type": "done", "state": {
                        "answer": fallback, "confidence": 0.0,
                        "need_human": False, "tools_called": [],
                        "reference_list": [], "chat_id": chat_id,
                    }})
                return
            except Exception as e:
                logger.warning("EmployeeAgent stream 失败，降级同步: %s", e)

        result = await run_in_threadpool(
            demo_engine.employee_chat, req.query, req.user_role, req.session_id, user_id=user_id,
        )
        yield _sse({"type": "token", "content": result["answer"]})
        yield _sse({"type": "done", "state": {
            "answer": result["answer"], "confidence": result["confidence"],
            "need_human": False, "intent": "", "target_agent": "",
            "tools_called": result.get("tools_called") or [],
            "reference_list": result.get("reference_list") or [],
            "chat_id": result.get("chat_id", 0),
        }})

    return StreamingResponse(event_source(), media_type="text/event-stream")


@router.get("/history", summary="员工历史")
def history(
    user: dict = Depends(get_current_user),
    session_id: str = Query("", description="会话ID，可空"),
    user_id: str = Query("", description="忽略：仅按登录 token 的员工本人过滤，防越权互访"),
):
    """员工历史（SDD 5.2.3）：仅返回当前登录员工本人的会话，员工间不可互访。

    强制鉴权：query 传入的 user_id 一律忽略，以 token 中的 username 为准，
    避免任意员工伪造 user_id 查看他人历史（用户反馈修复）。
    TODO(联调)：改查 B 的 chat_history 表（同样按当前用户过滤）。
    """
    data = demo_engine.employee_history(user.get("sub", ""), session_id)
    return ok({"history_list": [HistoryItem(**c).model_dump() for c in data]})


@router.get("/human-sessions", summary="转人工会话列表")
def human_sessions(user: dict = Depends(get_current_user)):
    """消费者转人工接入的会话列表（2026-09-16：员工端人工客服工作台）"""
    return ok({"items": demo_engine.human_sessions_list()})


@router.get("/human-session", summary="转人工会话消息明细")
def human_session(session_id: str = Query(...), user: dict = Depends(get_current_user)):
    """单个转人工会话的消息明细（消费者消息 + 员工回复）"""
    data = demo_engine.human_session_messages(session_id)
    if data is None:
        raise ApiException(code=1004, message="会话不存在或已关闭", http_status=404)
    return ok(data)


@router.post("/human-reply", summary="员工回复转人工会话")
def human_reply(req: HumanReplyRequest, user: dict = Depends(get_current_user)):
    """员工回复消费者（人工客服接入闭环：消费者端轮询可见）"""
    staff_name = str(user.get("sub", "客服"))
    if not demo_engine.staff_reply(req.session_id, staff_name, req.text):
        raise ApiException(code=1004, message="会话不存在或已关闭", http_status=404)
    return ok({"saved": True, "staff": staff_name})


@router.post("/human-end", summary="员工结束转人工会话")
def human_end(req: HumanEndRequest, user: dict = Depends(get_current_user)):
    """员工结束人工会话（2026-09-17：客服工作台"结束对话"按钮）。

    会话从工作台移除；消费者端再发消息回到正常 AI 问答通道。
    """
    staff_name = str(user.get("sub", "客服"))
    if not demo_engine.end_human_session(req.session_id, staff_name):
        raise ApiException(code=1004, message="会话不存在或已关闭", http_status=404)
    return ok({"ended": True})
