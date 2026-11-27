import re
from dataclasses import dataclass

ASSET_CODE = re.compile(r"[A-Z0-9][A-Z0-9-]{0,23}")
STAGES = ("none", "before_enqueue", "after_receipt")
REQUIRED = ("asset", "certificate", "failed_stage")


@dataclass(frozen=True)
class Request:
    asset: str
    certificate: str
    failed_stage: str
    predecessor: str | None


def check_code(kind, code):
    if not isinstance(code, str) or not ASSET_CODE.fullmatch(code):
        raise ValueError(f"{kind}只允许大写字母、数字及连字符")


def parse_entry(item):
    if not isinstance(item, dict) or set(item) not in ({*REQUIRED}, {*REQUIRED, "predecessor"}):
        raise ValueError("退役项需要 asset、certificate、failed_stage 字段，前置件写在 predecessor")
    check_code("炉号", item["asset"])
    check_code("证书号", item["certificate"])
    if item["failed_stage"] not in STAGES:
        raise ValueError("失败阶段只支持 none、before_enqueue、after_receipt")
    if "predecessor" not in item:
        return item, None
    predecessor = item["predecessor"]
    if not isinstance(predecessor, dict) or set(predecessor) != {"asset", "certificate"}:
        raise ValueError("前置件需要 asset 与 certificate 两个字段")
    check_code("前置件炉号", predecessor["asset"])
    check_code("前置件资料号", predecessor["certificate"])
    return item, (predecessor["asset"], predecessor["certificate"])


def parse(payload):
    if not isinstance(payload, dict):
        raise ValueError("请输入退役批次")
    until = payload.get("observe_until")
    if type(until) is not int or not 0 <= until <= 300:
        raise ValueError("观察时限为 0 到 300 秒")
    records = payload.get("requests")
    if not isinstance(records, list) or not 1 <= len(records) <= 120:
        raise ValueError("每批 1 到 120 台烘箱")
    entries = [parse_entry(item) for item in records]
    assets = [item["asset"] for item, _ in entries]
    if len(set(assets)) != len(assets):
        raise ValueError("同炉号不能重复提交")
    certificates = [item["certificate"] for item, _ in entries]
    if len(set(certificates)) != len(certificates):
        raise ValueError("同证书号不能重复使用")
    registered = {(item["asset"], item["certificate"]) for item, _ in entries}
    requests = []
    for item, predecessor in entries:
        if predecessor is None:
            requests.append(Request(item["asset"], item["certificate"], item["failed_stage"], None))
            continue
        if predecessor not in registered:
            raise ValueError(f"前置件 {predecessor[0]} / {predecessor[1]} 未在本批登记，或资料号与炉号对不上号")
        requests.append(Request(item["asset"], item["certificate"], item["failed_stage"], predecessor[0]))
    return requests, until
