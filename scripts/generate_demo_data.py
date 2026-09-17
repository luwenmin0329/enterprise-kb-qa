# -*- coding: utf-8 -*-
"""
M5-7 准备演示数据（SDD 14.3 十个演示案例）

负责人：B
依赖：M2-3（模拟数据）/ M2-1（表结构）
运行：./venv/bin/python scripts/generate_demo_data.py（幂等，可重复执行）

职责：为 SDD 14.3 十个演示案例补齐「问答日志」类演示数据——
  1) chat_history：约 200 条问答记录（消费者/客服/运营/新人/管理员，覆盖
     尺码咨询/物流查询/优惠券异常/破损赔付/券叠加/活动报名/SOP 学习/
     知识库维护/权限配置/统计面板全部案例的数据形态）；
  2) user_feedback：约 20 条反馈（正确/错误/部分有误），支撑统计面板「差评数」。

统计口径（供统计面板使用）：
  - 问答量 = chat_history 行数；置信度分布 = confidence 高/中/低（≥0.8 / 0.6~0.8 / <0.6）；
  - 高频问题 = 按 query 归一化后计数 TOP10；差评数 = user_feedback.feedback_type='错误'。

设计约束：
  - 引用 M2-3 真实数据 ID（商品 P0001/P0003、订单 O20260001、券 CP2026001、
    文档 doc001/doc004/doc014/doc028/doc040、工单 T20260001），保证与
    商品/工单/订单工具演示链路一致；
  - seed 固定（42）可复现；随机时间集中在最近 7 天（7 天/30 天统计均有数据）；
  - 幂等：执行时先清空 chat_history / user_feedback 再写入（演示数据可重置）。
"""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.config.constants import (
    ROLE_ADMIN, ROLE_CONSUMER, ROLE_OPERATION, ROLE_SERVICE, ROLE_TRAINEE,
)
from src.db.models import ChatHistory, UserFeedback
from src.db.session import get_db

random.seed(42)

# ── 从 DB 读真实用户映射（避免硬编码 user_id）──
def _load_user_map() -> dict:
    with get_db() as db:
        from src.db.models import SysUser
        rows = db.query(SysUser).all()
    return {u.username: u.user_id for u in rows}

# ── 演示问答模板库（引用真实数据 ID）──
# 每项: (query, answer, confidence, user_role, tools, refs)
# 注意：confidence 在生成时按分布微调，这里给基准值。

CONSUMER_TEMPLATES = [
    ("这款连衣裙 M 码适合多高的人穿？",
     "女士法式碎花连衣裙 M 码适合身高 160-165cm、体重 48-54kg 的顾客，详细尺码表请参考商品参数。",
     0.92, ["product"], ["P0001"]),
    ("儿童运动鞋 20cm 的脚穿哪个码？",
     "儿童轻便运动鞋按脚长选码，20cm 对应 33 码（脚长 19.5-20.5cm），详情见商品尺码表。",
     0.90, ["product"], ["P0003"]),
    ("订单 O20260001 现在到哪了？",
     "订单 O20260001 当前状态为运输中（中通快递 7743****），快件已到达南京分拨中心，预计 2 天内送达。",
     0.91, ["order"], []),
    ("订单 O20260002 显示已签收了吗？",
     "订单 O20260002 已于 2026-09-11 签收（签收人：本人），感谢您的购买。",
     0.93, ["order"], []),
    ("怎么申请退货？",
     "您可在订单详情页申请退货，符合 7 天无理由条件的商品按退换货SOP处理，具体流程见退换货SOP-退货流程。",
     0.86, ["confluence"], ["doc001"]),
    ("618 的满 199 减 30 券为什么用不了？",
     "抱歉，该券批次 CP2026001 已过期（有效期至 6 月 20 日），且仅限 618 活动商品使用，建议您查看最新可用优惠券。",
     0.45, ["confluence"], ["doc029", "doc031"]),
    ("优惠券叠加使用有什么规则？",
     "不同批次券是否可叠加需按券模板配置判断，满减券与折扣券一般不可叠加，具体见优惠券叠加规则。",
     0.78, ["confluence"], ["doc028"]),
    ("退货运费谁承担？",
     "非质量问题退货，运费由买家承担；商品质量问题由卖家承担运费，具体以退换货政策为准。",
     0.87, ["confluence"], ["doc001", "doc010"]),
    ("运费险怎么用？",
     "购买含运费险的商品，退货时可自动抵扣首重运费，理赔进度可在订单-售后中查看。",
     0.82, ["confluence"], ["doc010"]),
    ("什么时候发货？",
     "现货商品一般 48 小时内发货，预售商品以页面标注时间为准，您可在订单物流中查看实时进度。",
     0.80, ["order"], []),
    ("这个保温杯能装热水吗？",
     "316 不锈钢保温杯可装开水，杯身 500ml，保温时长约 12 小时，请勿放入微波炉加热。",
     0.88, ["product"], ["P0019"]),
    ("电动牙刷怎么充电？",
     "声波电动牙刷采用 Type-C 充电，充满约 4 小时，续航约 30 天，指示灯常亮表示充满。",
     0.89, ["product"], ["P0018"]),
    ("车厘子 2kg 装是空运吗？",
     "智利车厘子 2kg 礼盒采用冷链空运，产地直发，签收后请尽快冷藏保存。",
     0.85, ["product"], ["P0013"]),
    ("黑虎虾怎么保存？",
     "冷冻黑虎虾请置于 -18℃ 冷冻保存，解冻后请勿再次冷冻，保质期 12 个月。",
     0.84, ["product"], ["P0014"]),
    ("衣服洗了会缩水吗？",
     "连衣裙建议按洗涤标签冷水轻柔洗涤，自然晾干，材质含棉成分轻微缩水属正常现象。",
     0.76, ["product"], ["P0001"]),
    ("鞋子偏大还是偏小？",
     "儿童轻便运动鞋按标准脚长选码，脚背偏高可选大半码，具体参考商品尺码表。",
     0.74, ["product"], ["P0003"]),
    ("退款一般多久到账？",
     "退款申请通过后 1-3 个工作日内原路退回，具体时效见退款时效说明。",
     0.81, ["confluence"], ["doc003", "doc011"]),
    ("买东西有保修吗？",
     "3C 数码类商品享 12 个月官方保修，电器类享 3 年保修，详见商品详情页质保说明。",
     0.79, ["confluence"], ["doc021"]),
]

SERVICE_TEMPLATES = [
    ("商品破损怎么赔付？",
     "按商品破损赔付SOP：先引导消费者上传破损照片取证，核实后按破损程度补发或退款，参考工单 T20260001 同类案例。",
     0.90, ["confluence", "ticket", "product"], ["doc004", "T20260001", "P0004"]),
    ("工单 T20260001 的处理方案是什么？",
     "工单 T20260001（商品破损）处理方案：已核实破损属实，按售价 80% 退款并补发赠品，客户已接受。",
     0.92, ["ticket"], []),
    ("客诉升级标准是什么？",
     "涉及金额超 500 元、人身安全、舆情风险或重复投诉 3 次以上的客诉需升级至主管，见客诉处理规范。",
     0.85, ["confluence"], ["doc005"]),
    ("物流延误怎么处理？",
     "物流超时 48 小时未更新先安抚客户并催促快递，超 72 小时启动物流异常处理SOP，可申请补发或退款。",
     0.84, ["confluence"], ["doc008"]),
    ("价保怎么申请？",
     "价保期内商品降价可申请差价补偿，需提供订单号和降价截图，按价保处理SOP执行。",
     0.86, ["confluence", "ticket"], ["doc006", "doc012"]),
    ("发错货了怎么处理？",
     "发错货按发错货处理SOP：核实后免费补发正确商品，错发商品安排退回，运费由商家承担。",
     0.88, ["confluence"], ["doc007"]),
    ("生鲜坏果怎么赔付？",
     "生鲜食品按特殊品类售后规范：签收 24 小时内上传坏果照片，按损坏比例赔付或补发。",
     0.87, ["confluence"], ["doc009"]),
    ("退款金额有争议怎么处理？",
     "先核对退款明细与活动优惠分摊，如仍有争议走价保纠纷工单流程，参考工单 T20260004。",
     0.75, ["confluence", "ticket"], ["doc003", "T20260004"]),
]

OPERATION_TEMPLATES = [
    ("优惠券能叠加使用吗？",
     "满减券与折扣券不可叠加，同类型券取最优一档；平台券与店铺券可叠加，具体见优惠券叠加规则。",
     0.89, ["confluence", "product"], ["doc028", "CP2026001"]),
    ("618 活动报名规则是什么？",
     "618 大促报名要求：店铺综合评分≥4.7、商品库存≥500 件、价格力达标，详见平台活动报名规则 doc014。",
     0.88, ["confluence"], ["doc014"]),
    ("券的核销数据怎么看？",
     "可在运营后台查看各券批次核销统计（领取数/使用数/核销率），如 CP2026001 当前核销率 62.4%。",
     0.83, ["product"], ["CP2026001"]),
    ("满减券配置有什么规范？",
     "满减券门槛需满足平台价格管理规范，折扣券折扣上限 9 折，配置流程见券模板配置规范。",
     0.81, ["confluence"], ["doc033", "doc020"]),
    ("新人专享券怎么配置？",
     "新人专享券面向新注册用户发放，每人限领 1 张，配置流程见新人专享券配置流程 doc035。",
     0.84, ["confluence"], ["doc035"]),
    ("券风控冻结规则是什么？",
     "同一设备/账号批量领券触发风控时自动冻结，复核后解冻，规则见券风控与冻结处理规范。",
     0.82, ["confluence"], ["doc036"]),
    ("618 大促复盘数据在哪看？",
     "618 大促复盘报告见 doc023，券核销专项分析见 doc050，可结合运营面板查看。",
     0.80, ["confluence"], ["doc023", "doc050"]),
    ("商品上架有什么要求？",
     "商品上架需符合类目管理规范与商品上架规范，3C 数码类目需提供 3C 认证信息。",
     0.79, ["confluence"], ["doc017", "doc018"]),
]

TRAINEE_TEMPLATES = [
    ("售后 SOP 流程第一步是什么？",
     "售后处理第一步是核实客户诉求与订单信息，再按售后SOP培训手册逐类处理，手册见 doc040。",
     0.90, ["confluence"], ["doc040"]),
    ("工单系统怎么操作？",
     "工单系统操作见工单系统操作培训手册 doc042：接单→跟进→回访→归档四个环节。",
     0.89, ["confluence"], ["doc042"]),
    ("新人高频问题在哪里查？",
     "新人高频百问百答见 doc047，覆盖售前售后常见问题标准话术。",
     0.91, ["confluence"], ["doc047"]),
    ("客服话术有什么规范？",
     "客服沟通需遵循客服话术与沟通规范培训 doc041：先安抚情绪、再解决问题、最后确认满意度。",
     0.88, ["confluence"], ["doc041"]),
    ("培训考核怎么通过？",
     "新人培训需完成售后SOP、工单操作、话术规范三门课程并通过考核，见新人培训考核与认证指引 doc048。",
     0.85, ["confluence"], ["doc048"]),
    ("遇到舆情风险怎么处理？",
     "涉及舆情风险的客诉第一时间升级，按客诉升级与舆情识别培训 doc046 流程处理，禁止私自承诺。",
     0.83, ["confluence"], ["doc046"]),
]

ADMIN_TEMPLATES = [
    ("知识库文档有多少篇？",
     "当前知识库共 50 篇有效文档，覆盖售后SOP 13 篇、平台规则 13 篇、券规则 12 篇、培训手册 12 篇。",
     0.95, ["confluence"], ["doc001", "doc014", "doc028", "doc040"]),
    ("最近有哪些高频问题？",
     "最近 7 天高频问题 TOP3：退货运费谁承担、这款连衣裙 M 码适合多高的人穿、怎么申请退货。",
     0.93, ["confluence"], ["doc001", "doc010"]),
    ("敏感工单处理进展如何？",
     "敏感工单共 50 条，本周新增 3 条均已升级至主管处理中，您可查看工单详情。",
     0.90, ["ticket"], []),
    ("优惠券核销率达标了吗？",
     "当前 10 个券批次整体核销率 58.6%，其中 618 满减券核销率最高（72.3%）。",
     0.88, ["product"], ["CP2026001"]),
    ("知识库文档上传流程是什么？",
     "文档上传需提供 doc_id/title/source/resource/allowed_roles 等元信息，上传后系统自动建索引并增量同步。",
     0.87, ["confluence"], ["doc001"]),
    ("权限配置支持哪些角色？",
     "系统支持 5 类角色：消费者/客服/运营/新人/管理员，资源权限按 RBAC 映射表配置。",
     0.94, ["confluence"], []),
]

# 高频问题（刻意重复，支撑统计面板「高频问题 TOP10」）
HOT_QUESTIONS = [
    ("退货运费谁承担？", "非质量问题退货，运费由买家承担；商品质量问题由卖家承担，具体以退换货政策为准。", 0.87, ["confluence"], ["doc001", "doc010"]),
    ("这款连衣裙 M 码适合多高的人穿？", "女士法式碎花连衣裙 M 码适合身高 160-165cm、体重 48-54kg 的顾客。", 0.92, ["product"], ["P0001"]),
    ("怎么申请退货？", "您可在订单详情页申请退货，7 天无理由商品按退换货SOP处理。", 0.86, ["confluence"], ["doc001"]),
    ("什么时候发货？", "现货商品一般 48 小时内发货，预售商品以页面标注时间为准。", 0.80, ["order"], []),
    ("618 的满 199 减 30 券为什么用不了？", "该券批次已过期，且仅限 618 活动商品使用，建议查看最新可用券。", 0.45, ["confluence"], ["doc029"]),
    ("运费险怎么用？", "含运费险商品退货可自动抵扣首重运费，理赔进度在订单-售后中查看。", 0.82, ["confluence"], ["doc010"]),
    ("退款一般多久到账？", "退款申请通过后 1-3 个工作日内原路退回。", 0.81, ["confluence"], ["doc003"]),
    ("商品破损怎么赔付？", "按商品破损赔付SOP：上传破损照片核实后补发或退款。", 0.90, ["confluence", "ticket"], ["doc004", "T20260001"]),
    ("优惠券能叠加使用吗？", "满减券与折扣券不可叠加，同类型券取最优一档。", 0.89, ["confluence"], ["doc028"]),
    ("售后 SOP 流程第一步是什么？", "售后处理第一步是核实客户诉求与订单信息，再按 SOP 分类处理。", 0.90, ["confluence"], ["doc040"]),
]

ROLE_TO_USER = {  # 角色 → 候选账号
    ROLE_CONSUMER: ["consumer01", "consumer02"],
    ROLE_SERVICE: ["service01", "service02"],
    ROLE_OPERATION: ["operation01", "operation02"],
    ROLE_TRAINEE: ["trainee01", "trainee02"],
    ROLE_ADMIN: ["admin01", "admin02"],
}

ENDPOINT = {ROLE_CONSUMER: "consumer"}
ENDPOINT.update({r: "employee" for r in ROLE_TO_USER if r != ROLE_CONSUMER})


def _pick_conf(base: float, rng: random.Random) -> float:
    """按置信度分布微调：60% 高（≥0.8）/ 25% 中（0.6~0.8）/ 15% 低（<0.6）。"""
    r = rng.random()
    if r < 0.60:
        return round(min(base + rng.uniform(0, 0.05), 0.97), 2)
    if r < 0.85:
        return round(max(min(base + rng.uniform(-0.15, 0.05), 0.79), 0.60), 2)
    return round(max(min(base + rng.uniform(-0.35, -0.15), 0.55), 0.30), 2)


def _build_rows(user_map: dict, rng: random.Random) -> list:
    """生成 chat_history 行（user_feedback 在入库拿到 chat_id 后再构建）。"""
    chats: list[ChatHistory] = []
    now = datetime(2026, 9, 15, 18, 0, 0)

    def gen(templates: list, role: str, count: int, user_ids: list[int]) -> None:
        for i in range(count):
            t = rng.choice(templates)
            q, a, base_conf, tools, refs = t
            uid = rng.choice(user_ids)
            ts = now - timedelta(
                days=rng.randint(0, 29),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
            )
            chats.append(ChatHistory(
                user_id=uid,
                user_role=role,
                endpoint=ENDPOINT[role],
                session_id=f"S{rng.randint(10000, 99999)}",
                query=q,
                answer=a,
                confidence=_pick_conf(base_conf, rng),
                reference_list=refs,
                tools_called=tools,
                created_at=ts,
            ))

    # 高频问题：每类重复多次（支撑 TOP10）
    hot_counts = [16, 14, 10, 8, 7, 6, 6, 5, 5, 4]
    for (q, a, c, tools, refs), n in zip(HOT_QUESTIONS, hot_counts):
        for _ in range(n):
            uid = rng.choice(ROLE_TO_USER[ROLE_CONSUMER] + ROLE_TO_USER[ROLE_SERVICE])
            role = ROLE_CONSUMER if uid in [user_map[u] for u in ROLE_TO_USER[ROLE_CONSUMER]] else ROLE_SERVICE
            ts = now - timedelta(days=rng.randint(0, 13), hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
            chats.append(ChatHistory(
                user_id=uid, user_role=role, endpoint=ENDPOINT[role],
                session_id=f"S{rng.randint(10000, 99999)}",
                query=q, answer=a, confidence=_pick_conf(c, rng),
                reference_list=refs, tools_called=tools, created_at=ts,
            ))

    # 各端常规问答
    gen(CONSUMER_TEMPLATES, ROLE_CONSUMER, 55, [user_map[u] for u in ROLE_TO_USER[ROLE_CONSUMER]])
    gen(SERVICE_TEMPLATES, ROLE_SERVICE, 28, [user_map[u] for u in ROLE_TO_USER[ROLE_SERVICE]])
    gen(OPERATION_TEMPLATES, ROLE_OPERATION, 22, [user_map[u] for u in ROLE_TO_USER[ROLE_OPERATION]])
    gen(TRAINEE_TEMPLATES, ROLE_TRAINEE, 18, [user_map[u] for u in ROLE_TO_USER[ROLE_TRAINEE]])
    gen(ADMIN_TEMPLATES, ROLE_ADMIN, 12, [user_map[u] for u in ROLE_TO_USER[ROLE_ADMIN]])

    chats.sort(key=lambda c: c.created_at)
    return chats


def _build_feedbacks(chats: list, rng: random.Random) -> list:
    """user_feedback：约 20 条（正确 12 / 部分有误 5 / 错误 3 → 差评 3 条可演示）。"""
    feedbacks = []
    feedback_specs = [
        ("正确", "回答准确，解决了我的问题"), ("正确", "信息很全"), ("正确", "满意"),
        ("部分有误", "尺码建议和实际偏差了一点"), ("部分有误", "运费规则可以再详细些"),
        ("错误", "券用不了的原因没讲清楚"), ("错误", "物流信息更新不及时"),
    ]
    for i in range(20):
        src = chats[i * 9 % len(chats)]  # 取有代表性的记录打反馈
        ftype, reason = feedback_specs[i % len(feedback_specs)]
        feedbacks.append(UserFeedback(
            chat_id=src.chat_id, user_id=src.user_id,
            feedback_type=ftype, reason=reason,
            created_at=src.created_at + timedelta(minutes=rng.randint(2, 120)),
        ))
    return feedbacks


def main() -> int:
    user_map = _load_user_map()
    missing = [u for users in ROLE_TO_USER.values() for u in users if u not in user_map]
    if missing:
        print(f"[FAIL] 缺少演示账号: {missing}（请先运行 scripts/init_db.py）")
        return 1

    rng = random.Random(42)
    chats = _build_rows(user_map, rng)

    # 幂等：先清空再写入
    with get_db() as db:
        n1 = db.query(ChatHistory).delete()
        n2 = db.query(UserFeedback).delete()
        db.add_all(chats)
        db.flush()  # 生成自增 chat_id，供反馈关联
        feedbacks = _build_feedbacks(chats, rng)
        db.add_all(feedbacks)
        db.flush()
        total_chats = db.query(ChatHistory).count()
        total_fb = db.query(UserFeedback).count()

    print(f"== M5-7 演示数据生成完成 ==")
    print(f"  清空旧记录: chat_history {n1} 行 / user_feedback {n2} 行")
    print(f"  写入: chat_history {total_chats} 行 / user_feedback {total_fb} 行")

    # 断言：统计口径可支撑 SDD 14.3 统计面板
    import statistics
    confs = [c.confidence for c in chats]
    hi = sum(1 for x in confs if x >= 0.8)
    mid = sum(1 for x in confs if 0.6 <= x < 0.8)
    lo = sum(1 for x in confs if x < 0.6)
    print(f"  置信度分布: 高(≥0.8) {hi} / 中(0.6~0.8) {mid} / 低(<0.6) {lo}")
    assert hi > 0 and mid > 0 and lo > 0, "置信度分布缺少某档"

    from collections import Counter
    hot = Counter(c.query for c in chats).most_common(10)
    print("  高频问题 TOP10:")
    for q, n in hot:
        print(f"    {n:>3} 次 | {q}")
    assert len(hot) >= 10, "高频问题不足 10 条"

    errs = sum(1 for f in feedbacks if f.feedback_type == "错误")
    print(f"  反馈: {total_fb} 条（其中差评 {errs} 条）")
    assert errs >= 1, "缺少差评反馈（统计面板差评数无数据）"
    print("== 断言全部通过 ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())
