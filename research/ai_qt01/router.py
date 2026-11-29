"""Offline prototype; no network calls or billing. Limits must be verified externally."""
import sqlite3
import json

class Router:
    def __init__(self, path, limits):
        self.db = sqlite3.connect(path)
        self.limits = limits
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS usage(provider TEXT, period TEXT, units INTEGER, PRIMARY KEY(provider,period));
        CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, checkpoint TEXT, provider TEXT);
        """)
    def reserve(self, task, checkpoint, candidates, period, units):
        if not isinstance(units,int) or units <= 0:
            raise ValueError("positive integer units required")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for provider in candidates:
                limit = self.limits.get(provider,0)
                row = self.db.execute("SELECT units FROM usage WHERE provider=? AND period=?",(provider,period)).fetchone()
                used = row[0] if row else 0
                if used + units > limit * 7 // 10:
                    continue
                self.db.execute("INSERT INTO usage VALUES(?,?,?) ON CONFLICT(provider,period) DO UPDATE SET units=units+excluded.units",(provider,period,units))
                self.db.execute("INSERT OR REPLACE INTO tasks VALUES(?,?,?)",(task,json.dumps(checkpoint),provider))
                return provider
            self.db.execute("INSERT OR REPLACE INTO tasks VALUES(?,?,NULL)",(task,json.dumps(checkpoint)))
            return None

if __name__ == "__main__":
    r=Router(":memory:",{"primary":10,"backup":10})
    assert r.reserve("VL-test",{"step":1},["primary","backup"],"test",7)=="primary"
    assert r.reserve("VL-test",{"step":2},["primary","backup"],"test",7)=="backup"
    assert r.reserve("BG-test",{"step":1},["primary","backup"],"test",1) is None
    assert r.db.execute("SELECT provider FROM tasks WHERE id='BG-test'").fetchone()==(None,)
    print("offline quota/fallback assertions passed")
