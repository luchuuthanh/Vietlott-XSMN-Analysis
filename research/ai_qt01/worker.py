"""Local worker prototype. No API calls, no paid services."""
import sqlite3, time, json, uuid
class Queue:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=30)
        self.db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,payload TEXT,state TEXT,lease REAL,token TEXT,attempts INTEGER,result TEXT)")
        self.db.commit()
    def submit(self,id,payload):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO jobs VALUES(?,?,'pending',0,NULL,0,NULL)",(id,json.dumps(payload)))
    def claim(self,seconds=120):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            now=time.time()
            self.db.execute("UPDATE jobs SET state='failed' WHERE state='running' AND lease<=? AND attempts>=3",(now,))
            row=self.db.execute("SELECT id,payload FROM jobs WHERE state='pending' OR (state='running' AND lease<=?) ORDER BY rowid LIMIT 1",(now,)).fetchone()
            if not row:return None
            token=uuid.uuid4().hex
            self.db.execute("UPDATE jobs SET state='running',lease=?,token=?,attempts=attempts+1 WHERE id=?",(now+seconds,token,row[0]))
            return row[0],json.loads(row[1]),token
    def finish(self,id,token,result,ok=True):
        with self.db:
            return self.db.execute("UPDATE jobs SET state=?,result=? WHERE id=? AND token=? AND state='running' AND lease>?",("done" if ok else "failed",json.dumps(result),id,token,time.time())).rowcount==1
def run(queue,handlers):
    while True:
        job=queue.claim()
        if job is None:
            time.sleep(2)
            continue
        id,payload,token=job
        try:
            result=handlers[payload["kind"]](payload)
            queue.finish(id,token,result)
        except Exception as exc:
            queue.finish(id,token,{"error_type":type(exc).__name__},False)
if __name__=="__main__":
    q=Queue(":memory:")
    q.submit("demo",{"kind":"test"})
    q.submit("demo",{"kind":"test"})
    a=q.claim()
    assert q.claim() is None
    assert not q.finish(a[0],"wrong",{})
    assert q.finish(a[0],a[2],{"ok":True})
    assert q.claim() is None
    print("queue smoke test passed")
