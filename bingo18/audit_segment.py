"""Offline structural audit only; no network or public ingestion."""
from datetime import datetime

def normalize_id(value):
    if type(value) is int:
        return value
    if isinstance(value, str) and len(value) == 7 and value.isascii() and value.isdecimal():
        return int(value)
    return None

def audit(rows, first, last):
    original_bounds = (first, last)
    first, last = normalize_id(first), normalize_id(last)
    if type(first) is not int or type(last) is not int or first < 1 or last < first:
        return [("invalid_range", original_bounds)]
    seen = {}
    issues = []
    times = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            issues.append(("invalid_row", index))
            continue
        key = normalize_id(row.get("id"))
        if type(key) is not int or not first <= key <= last:
            issues.append(("invalid_id", row.get("id")))
            continue
        if key in seen:
            issues.append(("duplicate" if seen[key] == row else "conflict", key))
            continue
        seen[key] = row
        stamp = row.get("time")
        if stamp is not None:
            try:
                parsed = datetime.fromisoformat(stamp)
                if parsed.utcoffset() is None:
                    raise ValueError("timezone required")
                times[key] = parsed
            except (ValueError, TypeError):
                issues.append(("invalid_time", key))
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
        if key not in times or key+1 not in times:
            continue
        x, y = times[key], times[key+1]
        if y <= x or (x.date() == y.date() and (y-x).total_seconds() != 360):
            issues.append(("cadence_review", key))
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
    assert ("invalid_time",1) in audit([dict(a,time="bad")],1,1)
    assert ("invalid_time",1) in audit([dict(a,time="")],1,1)
    assert ("invalid_time",1) in audit([dict(a,time="2026-01-01T10:00:00")],1,1)
    assert ("invalid_time",2) in audit([a,dict(b,time=123)],1,2)
    assert audit([dict(a,time=None)],1,1)==[]
    assert ("cadence_review",1) in audit([a,dict(b,time="2025-12-31T10:00:00+07:00")],1,2)
    assert audit([],2,1)==[("invalid_range",(2,1))]
    assert audit([],0,1)==[("invalid_range",(0,1))]
    assert audit([],True,1)==[("invalid_range",(True,1))]
    assert audit([],1,"2")==[("invalid_range",(1,"2"))]
    c = dict(a, id="0182104")
    d = dict(b, id="0182105")
    assert audit([c,d],"0182104","0182105")==[]
    assert c["id"]=="0182104"
    assert ("missing",182105) in audit([c],"0182104","0182105")
    assert ("invalid_id","01821x4") in audit([dict(c,id="01821x4")],"0182104","0182104")
    assert audit([None],1,1)==[("invalid_row",0),("missing",1)]
    assert audit([None,a,b],1,2)==[("invalid_row",0)]
    assert audit([[],a,"bad",b,42],1,2)==[("invalid_row",0),("invalid_row",2),("invalid_row",4)]
    print("25 synthetic assertions passed; not source QA")

if __name__ == "__main__":
    selftest()
