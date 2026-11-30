"""Offline structural audit only; no network or public ingestion."""
from datetime import datetime

def audit(rows, first, last):
    seen = {}
    issues = []
    for row in rows:
        key = row.get("id")
        if type(key) is not int or not first <= key <= last:
            issues.append(("invalid_id", key))
            continue
        if key in seen:
            issues.append(("duplicate" if seen[key] == row else "conflict", key))
            continue
        seen[key] = row
        nums = row.get("numbers")
        if not isinstance(nums, list) or len(nums) != 3 or any(type(n) is not int or not 1 <= n <= 6 for n in nums):
            issues.append(("invalid_numbers", key))
        elif type(row.get("total")) is not int or sum(nums) != row["total"]:
            issues.append(("invalid_total", key))
    for key in range(first, last + 1):
        if key not in seen:
            issues.append(("missing", key))
    for key in sorted(seen):
        if key + 1 not in seen:
            continue
        a, b = seen[key].get("time"), seen[key+1].get("time")
        if not a or not b:
            continue
        try:
            x, y = datetime.fromisoformat(a), datetime.fromisoformat(b)
            if x.tzinfo is None or y.tzinfo is None:
                raise ValueError("timezone required")
            if x.date() == y.date() and (y-x).total_seconds() != 360:
                issues.append(("cadence_review", key))
        except (ValueError, TypeError):
            issues.append(("invalid_time", key))
    return issues

def selftest():
    a = dict(id=1, numbers=[1,2,3], total=6, time="2026-01-01T10:00:00+07:00")
    b = dict(id=2, numbers=[6,6,6], total=18, time="2026-01-01T10:06:00+07:00")
    assert audit([a,b],1,2)==[]
    assert ("missing",2) in audit([a],1,2)
    assert ("duplicate",1) in audit([a,a,b],1,2)
    assert ("conflict",1) in audit([a,dict(a,total=7),b],1,2)
    assert ("invalid_total",1) in audit([dict(a,total=7),b],1,2)
    assert ("invalid_numbers",1) in audit([dict(a,numbers=[0,2,3]),b],1,2)
    assert ("cadence_review",1) in audit([a,dict(b,time="2026-01-01T10:07:00+07:00")],1,2)
    assert audit([a,b],1,2)==[]
    print("8 synthetic assertions passed; not source QA")

if __name__ == "__main__":
    selftest()
