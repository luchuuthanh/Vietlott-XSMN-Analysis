"""Replay the CHECK01 merge and verify byte preservation and repeatability."""
import csv
from collections import Counter
from pathlib import Path
from merge_verified_daily_overlays import CANONICAL, main

root = Path('reports/XSMN-FIX01')
initial = CANONICAL.read_bytes()
with CANONICAL.open(encoding='utf-8-sig') as stream:
    latest = max(row['date'] for row in csv.DictReader(stream))
if latest == '2026-11-28':
    with CANONICAL.open('ab') as target:
        target.write((root / 'canonical-2026-11-29.rows').read_bytes())
main()
after = CANONICAL.read_bytes()
assert after.startswith(initial), 'Historical bytes changed'
main()
assert after == CANONICAL.read_bytes(), 'Retry changed canonical CSV'
with CANONICAL.open(encoding='utf-8-sig') as stream:
    rows = [r for r in csv.DictReader(stream) if '2026-11-27' <= r['date'] <= '2026-12-03']
assert len({(r['date'],r['province'],r['prize'],r['prize_order']) for r in rows}) == len(rows) == 396
for d in sorted({r['date'] for r in rows}):
    counts = Counter(r['province'] for r in rows if r['date']==d)
    assert all(v==18 for v in counts.values()) and len(counts)==(4 if d=='2026-11-28' else 3)
    print(d, sum(counts.values()), dict(counts))
with (root/'canonical_27nov_03dec.csv').open('w',newline='',encoding='utf-8-sig') as stream:
    writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print('Original bytes preserved; repeat merge added zero rows.')
