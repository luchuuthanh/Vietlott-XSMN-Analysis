import json, sys
from datetime import datetime, timezone

def audit(tasks, now):
    findings=[]
    for t in tasks:
        issues=[]
        for k in ('assigned_at','accepted_at','started_at'):
            if not t.get(k): issues.append('missing_'+k)
        if not t.get('evidence'): issues.append('missing_evidence')
        if t.get('status') not in ('DONE','CLOSED') and now > datetime.fromisoformat(t['deadline']): issues.append('overdue')
        if t.get('status') in ('DONE','CLOSED') and (issues or not t.get('handover') or not t.get('acceptance')): issues.append('reject_closure')
        if issues: findings.append({'id':t['id'],'issues':issues,'escalate_to':'AI-PA' if 'overdue' in issues else 'AI-GM'})
    return findings

if __name__=='__main__':
    with open(sys.argv[1]) as f: tasks=json.load(f)
    findings=audit(tasks,datetime.now(timezone.utc))
    print(json.dumps(findings,indent=2)); sys.exit(bool(findings))
