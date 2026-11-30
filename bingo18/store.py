"""Isolated archive. No network, wagering or prediction."""
import sqlite3
import json
from datetime import datetime

class Archive:
    def __init__(self, path, simulated=True):
        self.db = sqlite3.connect(path)
        self.mode = "simulation" if simulated else "public"
        self.db.execute("CREATE TABLE IF NOT EXISTS draws (mode TEXT, draw_id TEXT, published TEXT, payload TEXT, source TEXT, PRIMARY KEY(mode,draw_id))")
        self.db.execute("CREATE TABLE IF NOT EXISTS conflicts (mode TEXT, draw_id TEXT, published TEXT, payload TEXT, source TEXT, original_published TEXT, original_payload TEXT)")
    def put(self, draw_id, published, payload, source, verified=False):
        if not isinstance(draw_id,str) or not draw_id.strip() or not source or not isinstance(payload,dict) or not payload:
            raise ValueError("invalid record")
        dt = datetime.fromisoformat(published)
        if dt.tzinfo is None:
            raise ValueError("timezone required")
        if self.mode == "public":
            # Fail closed until official response verification is implemented.
            # A caller-supplied flag is not evidence of provenance.
            raise ValueError("public ingestion disabled pending official source verification")
        raw = json.dumps(payload,sort_keys=True,ensure_ascii=False,allow_nan=False)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.db.execute("SELECT published,payload FROM draws WHERE mode=? AND draw_id=?",(self.mode,draw_id)).fetchone()
            if old:
                if old == (published,raw):
                    return "duplicate"
                self.db.execute("INSERT INTO conflicts VALUES (?,?,?,?,?,?,?)", (self.mode,draw_id,published,raw,source,*old))
                return "conflict"
            self.db.execute("INSERT INTO draws VALUES (?,?,?,?,?)",(self.mode,draw_id,published,raw,source))
            return "inserted"
    def conflicts(self):
        return self.db.execute("SELECT draw_id,published,payload,source,original_published,original_payload FROM conflicts WHERE mode=? ORDER BY rowid",(self.mode,)).fetchall()
    def rows(self):
        return self.db.execute("SELECT draw_id,published,payload,source FROM draws WHERE mode=? ORDER BY published,draw_id",(self.mode,)).fetchall()
    def missing(self, expected_ids):
        return sorted(set(expected_ids)-{r[0] for r in self.rows()})

def selftest():
    a=Archive(":memory:")
    t="2026-11-29T12:00:00+07:00"
    assert a.put("fixture-1",t,{"fixture":1},"synthetic")=="inserted"
    assert a.put("fixture-1",t,{"fixture":1},"synthetic")=="duplicate"
    assert a.put("fixture-1",t,{"fixture":2},"synthetic")=="conflict"
    assert len(a.conflicts()) == 1
    assert a.conflicts()[0][0] == "fixture-1"
    assert a.missing(["fixture-1","fixture-2"])==["fixture-2"]
    assert a.put("fixture-2",t,{"fixture":2},"synthetic")=="inserted"
    assert not a.missing(["fixture-1","fixture-2"])
    assert len(a.rows())==2
    b=Archive(":memory:",simulated=False)
    try:
        b.put("fixture-1",t,{"fixture":1},"synthetic")
    except ValueError:
        pass
    else:
        raise AssertionError("unverified accepted")
    print("10 checks passed; synthetic only")

if __name__=="__main__":
    selftest()
