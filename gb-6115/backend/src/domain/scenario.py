from .delivery import replay
from .fixtures import FIXTURES
from .inputs import parse
from .workshop import RetirementTables


CONFIG = {
    "title": "砖枫热作·烘箱退役证书交卷",
    "team": "砖枫热作 10 人设备退役及档案室",
    "description": "一起登记炉体退役和证书待交卷事件，共用排风道的烘箱按拆除先后等候前置确认，回放值守断联与租约补领，并检查归档副作用只发生一次。",
    "direction": "事务外盒与幂等交付",
    "mechanism": "PostgreSQL 事务外盒、前置确认门控、成环登记退回、租约确认代次、唯一键收据和故障后重领。",
    "modules": ["退役交接台", "炉体退役批次", "外盒回放", "证书回执"],
    "unit": "退役卷",
    "max_parameter": 300,
    "default_parameter": 12,
    "parameter_label": "归档领取租期（秒）",
    "facts": ["原子登记", "前置续办", "成环退回", "租约续领", "幂等收据"],
    "palette": 15,
    "fixture": "ovens-retirement-1124.json",
}


def validate(payload):
    parse(payload)


def describe(row, predecessor, rejected, live):
    if row["asset"] in rejected:
        return "登记退回·循环等待", "rejected"
    if row["certificate"] is None:
        return "退役已撤销", "revoked"
    if row["acknowledged"]:
        return "已确认", "delivered"
    if predecessor is not None and predecessor not in live:
        reason = "前置登记退回" if predecessor in rejected else "前置退役已撤销"
        return f"卡在 {predecessor}（{reason}）", "stuck"
    if predecessor is not None and not live[predecessor]:
        return f"等候前置确认（{predecessor}）", "waiting"
    return "租约待补领", "pending"


def run(payload, parameter, db):
    requests, until = parse(payload)
    tables = RetirementTables(db)
    tables.create(requests)
    for request in requests:
        tables.retire(request)
    rejected = tables.reject_cycles()
    suppressed = replay(tables, until, parameter)
    certificates = {request.asset: request.certificate for request in requests}
    predecessors = {request.asset: request.predecessor for request in requests}
    live = tables.outbox_states()
    counts = {"delivered": 0, "pending": 0, "waiting": 0, "stuck": 0, "revoked": 0, "rejected": 0}
    rows = []
    receipts = 0
    for row in tables.result_rows():
        predecessor = predecessors[row["asset"]]
        state, kind = describe(row, predecessor, rejected, live)
        counts[kind] += 1
        receipts += row["archived_at"] is not None
        rows.append({
            "炉体": row["asset"],
            "退役证书": row["certificate"],
            "前置件": f"{predecessor} · {certificates[predecessor]}" if predecessor else None,
            "领取次数": row["attempts"] or 0,
            "收据时间 s": row["archived_at"],
            "交卷状态": state,
        })
    summary = (
        f"已确认 {counts['delivered']} 张，租约待补领 {counts['pending']} 张，"
        f"等候前置 {counts['waiting']} 张，卡在前置 {counts['stuck']} 张，"
        f"退回成环登记 {counts['rejected']} 条，撤销退役 {counts['revoked']} 条；"
        f"唯一约束抑制 {suppressed} 次重复归档。"
    )
    return {
        "summary": summary,
        "metrics": {
            "确认交卷": counts["delivered"], "租约待补领": counts["pending"], "等候前置": counts["waiting"],
            "卡在前置": counts["stuck"], "退役撤销": counts["revoked"], "登记退回": counts["rejected"],
            "收据行": receipts, "拦截重复": suppressed,
        },
        "rows": rows,
    }
