from uuid import uuid4

from sqlalchemy import text


class DrillAbort(Exception):
    pass


def find_cycle_members(edges):
    """Return nodes lying on a directed cycle.

    Every node has at most one outgoing edge (its predecessor), so following
    edges from any node either leaves the graph (dangling reference to a
    revoked registration) or repeats a node, which closes a cycle.
    """
    members = set()
    state = {}
    for start in edges:
        if start in state:
            continue
        path = []
        node = start
        while node is not None and node not in state:
            state[node] = "visiting"
            path.append(node)
            node = edges.get(node)
            if node not in edges:
                node = None
        if node is not None and state[node] == "visiting":
            members.update(path[path.index(node):])
        for item in path:
            state[item] = "done"
    return members


class RetirementTables:
    def __init__(self, db):
        self.db = db
        suffix = uuid4().hex[:12]
        self.assets = f"oven_asset_{suffix}"
        self.outbox = f"oven_outbox_{suffix}"
        self.receipts = f"oven_receipt_{suffix}"

    def create(self, requests):
        for table, fields in (
            (self.assets, "asset text PRIMARY KEY, certificate text UNIQUE"),
            (self.outbox, f"""
                event_key text PRIMARY KEY, asset text NOT NULL UNIQUE REFERENCES {self.assets},
                predecessor text REFERENCES {self.assets}, interrupt_ack boolean NOT NULL,
                attempts integer NOT NULL DEFAULT 0,
                lease_until integer NOT NULL DEFAULT 0, acknowledged boolean NOT NULL DEFAULT false
            """),
            (self.receipts, f"event_key text PRIMARY KEY REFERENCES {self.outbox}, archived_at integer NOT NULL"),
        ):
            self.db.execute(text(f"CREATE TEMP TABLE {table} ({fields}) ON COMMIT DROP"))
        self.db.execute(text(f"INSERT INTO {self.assets} (asset) VALUES (:asset)"), [
            {"asset": request.asset} for request in requests
        ])

    def retire(self, request):
        try:
            with self.db.begin_nested():
                self.db.execute(text(f"""
                    UPDATE {self.assets} SET certificate = :certificate WHERE asset = :asset
                """), {"asset": request.asset, "certificate": request.certificate})
                if request.failed_stage == "before_enqueue":
                    raise DrillAbort
                self.db.execute(text(f"""
                    INSERT INTO {self.outbox} (event_key, asset, predecessor, interrupt_ack)
                    VALUES (:certificate, :asset, :predecessor, :interrupt_ack)
                """), {
                    "certificate": request.certificate,
                    "asset": request.asset,
                    "predecessor": request.predecessor,
                    "interrupt_ack": request.failed_stage == "after_receipt",
                })
        except DrillAbort:
            return

    def reject_cycles(self):
        edges = dict(self.db.execute(text(f"""
            SELECT asset, predecessor FROM {self.outbox}
        """)).tuples().all())
        members = find_cycle_members(edges)
        for asset in sorted(members):
            with self.db.begin_nested():
                self.db.execute(text(f"DELETE FROM {self.outbox} WHERE asset = :asset"), {"asset": asset})
                self.db.execute(text(f"""
                    UPDATE {self.assets} SET certificate = NULL WHERE asset = :asset
                """), {"asset": asset})
        return members

    def outbox_states(self):
        return dict(self.db.execute(text(f"""
            SELECT asset, acknowledged FROM {self.outbox}
        """)).tuples().all())

    def result_rows(self):
        return self.db.execute(text(f"""
            SELECT a.asset, a.certificate, o.attempts, o.acknowledged, r.archived_at
            FROM {self.assets} AS a
            LEFT JOIN {self.outbox} AS o ON a.asset = o.asset
            LEFT JOIN {self.receipts} AS r ON o.event_key = r.event_key
            ORDER BY a.asset COLLATE "C"
        """)).mappings().all()
