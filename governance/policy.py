def gate(record):
    if record.get("branch") != "research/xsmn-ai-governance":
        return "BLOCKED"
    if record.get("paid") or record.get("production_write"):
        return "BLOCKED"
    if record.get("overdue") and not record.get("complete"):
        return "ESCALATE"
    if not record.get("complete"):
        return "OPEN"
    if not all(record.get(k) for k in ("commit","test_evidence","source_evidence")):
        return "RETURN"
    if record.get("review") != "PASS" or record.get("audit") != "PASS":
        return "RETURN"
    return "CANDIDATE_PASS"

if __name__ == "__main__":
    base=dict(branch="research/xsmn-ai-governance",complete=True,commit="fixture",test_evidence="fixture",source_evidence="fixture",review="PASS",audit="PASS")
    assert gate(base)=="CANDIDATE_PASS"
    assert gate(dict(base,audit="FAIL"))=="RETURN"
    assert gate(dict(base,test_evidence=""))=="RETURN"
    assert gate(dict(base,complete=False,overdue=True))=="ESCALATE"
    assert gate(dict(base,branch="main"))=="BLOCKED"
    assert gate(dict(base,production_write=True))=="BLOCKED"
    assert gate(dict(base,paid=True))=="BLOCKED"
    print("7 synthetic policy tests passed; no operational acceptance")
