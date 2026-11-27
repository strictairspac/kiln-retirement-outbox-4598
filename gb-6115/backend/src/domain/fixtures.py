REQUESTS = [
    {"asset": "OV-225", "certificate": "RET-1124-03", "failed_stage": "none",
     "predecessor": {"asset": "OV-203", "certificate": "RET-1124-01"}},
    {"asset": "OV-203", "certificate": "RET-1124-01", "failed_stage": "after_receipt"},
    {"asset": "OV-217", "certificate": "RET-1124-02", "failed_stage": "before_enqueue"},
    {"asset": "OV-231", "certificate": "RET-1124-04", "failed_stage": "none",
     "predecessor": {"asset": "OV-217", "certificate": "RET-1124-02"}},
    {"asset": "OV-240", "certificate": "RET-1124-05", "failed_stage": "none",
     "predecessor": {"asset": "OV-241", "certificate": "RET-1124-06"}},
    {"asset": "OV-241", "certificate": "RET-1124-06", "failed_stage": "none",
     "predecessor": {"asset": "OV-240", "certificate": "RET-1124-05"}},
    {"asset": "OV-248", "certificate": "RET-1124-07", "failed_stage": "after_receipt",
     "predecessor": {"asset": "OV-225", "certificate": "RET-1124-03"}},
]

FIXTURES = [
    {
        "code": "OV-1124-CLOSE",
        "title": "封板退役批次",
        "description": "共用排风道的烘箱按拆除先后交卷：一台收据写入后断联，一台退役事务撤销并卡住后件，"
                       "两台登记成环被退回，续办重试沿用原收据。",
        "payload": {"observe_until": 40, "requests": REQUESTS},
    },
    {
        "code": "OV-1124-SHORT",
        "title": "短值守窗口",
        "description": "值守观察在第一张证书租约到期前结束，保留待确认事件与等候前置的退役卷。",
        "payload": {"observe_until": 3, "requests": REQUESTS},
    },
]
