# -*- coding: utf-8 -*-
"""FastAPI 主入口（SDD 14.1 / 5.2 / 9.1 / 13）
- 应用初始化、CORS、trace_id 中间件、请求日志、全局异常处理、路由注册
- 健康检查：/health、/health/deps、/ready（SDD 9.1）
启动：uvicorn src.api.main:app --reload --port 8000
"""
import logging
import os
import time

from dotenv import load_dotenv

# 读取 .env（API Key 等敏感信息只放 .env，不进代码）
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .response import new_trace_id, ok, register_exception_handlers, set_trace_id, get_trace_id

logger = logging.getLogger("zhida.api")


class _TraceFilter(logging.Filter):
    """日志中注入 trace_id（SDD 5.2：trace_id 写入日志方便追踪）"""
    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = get_trace_id() or "-"
        return True


def _setup_logging() -> None:
    log_dir = os.getenv("LOG_DIR", "logs")
    os.makedirs(log_dir, exist_ok=True)
    fmt = "%(asctime)s [%(levelname)s] %(name)s trace=%(trace_id)s %(message)s"
    logging.basicConfig(level=logging.INFO, format=fmt)
    for h in logging.root.handlers:
        h.addFilter(_TraceFilter())
    # 同时输出到文件 logs/api.log（SDD 8.4 日志分类；TODO(联调): 关键日志入库 B 的日志表）
    fh = logging.FileHandler(os.path.join(log_dir, "api.log"), encoding="utf-8")
    fh.setFormatter(logging.Formatter(fmt))
    fh.addFilter(_TraceFilter())
    logging.getLogger("zhida").addHandler(fh)


def create_app() -> FastAPI:
    _setup_logging()

    app = FastAPI(
        title="知答 API",
        description="电商企业双端智能问答 Agent 系统 API（SDD V2.0 Demo）",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS：允许前后端本地开发端口（SDD 前端 5173 / 5174）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173", "http://127.0.0.1:5173",
            "http://localhost:5174", "http://127.0.0.1:5174",
            # 局域网访问（vite --host 后手机/局域网设备访问；2026-09-16 补充，本机真实 IP 192.168.10.40）
            "http://192.168.10.9:5173", "http://192.168.10.9:5174",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def trace_middleware(request: Request, call_next):
        """每个请求生成唯一 trace_id（SDD 5.2 / SUPPLEMENT 7.1）并记录请求日志"""
        tid = new_trace_id()
        set_trace_id(tid)
        start = time.perf_counter()
        response = await call_next(request)
        cost_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Trace-Id"] = tid
        logger.info("%s %s -> %s (%.1fms)", request.method, request.url.path,
                    response.status_code, cost_ms)
        return response

    register_exception_handlers(app)

    # 启动时建表（幂等）：供 B 的 MCP 工具写 tool_call_log / unauthorized_log（SDD 8.3/8.4）
    # 注：knowledge_meta / work_order_meta 的种子数据由 B 的 generate_mock_data.py 写入（README 契约）
    from src.db.session import init_models
    init_models()

    # 路由注册（SDD 14.1）
    from .routes import admin, auth, consumer, employee, feedback, shop
    app.include_router(auth.router)
    app.include_router(consumer.router)
    app.include_router(employee.router)
    app.include_router(admin.router)
    app.include_router(feedback.router)
    app.include_router(shop.router)

    # ---------- 商品主图静态服务（修复：消费者端商品图片不显示） ----------
    # B 的 data/raw/products/products.json 中 image_url 为相对路径（如 images/P0001.jpg），
    # 真实图片文件位于 data/raw/products/images/*.jpg。
    # 挂载在 /api/shop/images 下：① 走 vite 开发代理 /api 自动转发到 8000，前端无需改代理配置；
    # ② 与 /api/shop/* 业务路由前缀不同，互不冲突。
    from src.config.settings import BASE_DIR
    images_dir = BASE_DIR / "data" / "raw" / "products" / "images"
    if images_dir.is_dir():
        app.mount(
            "/api/shop/images",
            StaticFiles(directory=str(images_dir)),
            name="shop_images",
        )
        logger.info("商品主图静态服务已挂载: %s -> /api/shop/images", images_dir)
    else:
        logger.warning("商品主图目录不存在，跳过挂载: %s", images_dir)

    # ---------- 健康检查（SDD 9.1） ----------
    @app.get("/health", summary="整体健康")
    def health():
        return {"status": "ok"}

    @app.get("/health/deps", summary="依赖健康")
    def health_deps():
        # Demo：数据库为 SQLite（B 的 src/db 建表）；MCP 四类工具已注册（B 交付）
        return {
            "database": "ok(sqlite)",
            "vector_store": "not_connected",
            "mcp": "connected(confluence/ticket/product/order)",
            "llm": "not_connected",
        }

    @app.get("/ready", summary="就绪检查")
    def ready():
        return {"ready": True}

    @app.get("/", summary="服务信息")
    def root():
        return ok({"service": "zhida-api", "docs": "/docs", "health": "/health"})

    return app


app = create_app()
