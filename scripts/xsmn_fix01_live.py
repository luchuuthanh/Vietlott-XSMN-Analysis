"""Compare dated result tables and append only a complete, matching draw."""
import csv
import json
import re
import unicodedata
from datetime import datetime, time
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

from lxml import html
from merge_verified_daily_overlays import CANONICAL, COLS, COUNTS, SCHEDULE, WIDTH, main as merge

ZONE = ZoneInfo('Asia/Ho_Chi_Minh')
PRIZES = ['ĐB', *(f'G{i}' for i in range(1, 9))]


def station(label):
    label = label.replace('TP. Hồ Chí Minh', 'TP. HCM').replace('Đ', 'D')
    return ''.join(c for c in unicodedata.normalize('NFD', label) if not unicodedata.combining(c))


def tables(body, source, day):
    root = html.fromstring(body.decode('utf-8-sig'))
    rows = {}
    if source == 'minhngoc':
        for table in root.xpath('//table[@class="bkqtinhmiennam"]'):
            if table.xpath('string(./tbody/tr/td[@class="ngay"]/a)').strip() != day.strftime('%d/%m/%Y'):
                continue
            title = table.getparent().getprevious().xpath('string(.//div[@class="title"]/a)')
            name = station(title.split(' - ')[0].removeprefix('KẾT QUẢ XỔ SỐ '))
            for row in table.xpath('./tbody/tr[td[starts-with(@class,"giai")]]'):
                cell = row.xpath('./td')[1]
                code = cell.get('class').removeprefix('giai')
                key = name, 'ĐB' if code == 'db' else 'G'+code
                if key in rows:
                    raise ValueError(f'duplicate cell: {key}')
                rows[key] = [v.strip() for v in cell.itertext() if v.strip()]
    else:
        for table in root.xpath('//table[@data-region="mn" and @data-date=$day]', day=day.isoformat()):
            names = [station(x) for x in table.xpath('./thead/tr/th/a/text()')]
            for row in table.xpath('./tbody/tr'):
                code = row.xpath('string(./th)').strip()
                for name, cell in zip(names, row.xpath('./td'), strict=True):
                    key = name, code
                    if key in rows:
                        raise ValueError(f'duplicate cell: {key}')
                    rows[key] = cell.xpath('.//span[@data-n]/text()')
    return rows


def canonical(day):
    with CANONICAL.open(encoding='utf-8-sig') as stream:
        records = [r for r in csv.DictReader(stream) if r['date'] == day.isoformat()]
    result = {}
    for row in records:
        key = row['province'], row['prize'].replace('DB', 'ĐB'), int(row['prize_order'])
        if key in result:
            raise ValueError(f'duplicate canonical key {key}')
        result[key] = row['number']
    return result


def run():
    now = datetime.now(ZONE)
    day = now.date()
    stamp = day.strftime('%d-%m-%Y')
    folder = Path('live-evidence') / now.strftime('%Y%m%dT%H%M%S%z')
    folder.mkdir(parents=True)
    sources = {'minhngoc': f'https://www.xosominhngoc.com/free/kqxs/mien-nam/{stamp}.html',
               'xskt': f'https://xskt.in.net/xsmn/{stamp}.html'}
    parsed = []
    for name, url in sources.items():
        path = folder / (name+'.html')
        result = subprocess.run(['curl','--silent','--show-error','--location','--retry','1',
                                 '--max-time','15','--output',str(path),'--write-out',
                                 '%{http_code} %{url_effective}',url], capture_output=True,text=True)
        print(name, result.stdout, result.stderr.strip(), flush=True)
        if result.returncode or not result.stdout.startswith('200 '):
            raise RuntimeError(f'{name} HTTP retrieval failed')
        body = path.read_bytes()
        parsed.append(tables(body, name, day))
    expected = {(s,p) for s in SCHEDULE[day.weekday()] for p in PRIZES}
    verified = {}
    matches = True
    with (folder/'comparison.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        writer = csv.writer(stream)
        writer.writerow(['date','station','prize','minhngoc','xskt','result'])
        for key in sorted(expected | parsed[0].keys() | parsed[1].keys()):
            a,b = [rows.get(key,[]) for rows in parsed]
            prize = key[1]
            valid = (key in expected and a == b and len(a) == COUNTS[prize]
                     and all(re.fullmatch(r'[0-9]{%d}' % WIDTH[prize], n) for n in a))
            state = 'KHỚP' if valid else ('CHƯA CÓ' if not a or not b else 'LỆCH')
            writer.writerow([day,*key,' '.join(a),' '.join(b),state])
            matches &= valid
            for i,n in enumerate(a,1):
                verified[(*key,i)] = n
    if not all(parsed):
        print(f'skipped: chưa có kết quả ngày {day}',flush=True)
        return 3
    if not matches:
        raise ValueError('Incomplete draw, invalid prize or source disagreement')
    if not time(16,40) <= datetime.now(ZONE).time() < time(17):
        raise ValueError('Outside 16:40–17:00 VN')
    existing = canonical(day)
    if existing:
        if existing != verified:
            raise ValueError('Existing history differs; refusing overwrite')
    else:
        overlay = Path(f'data/xsmn_daily_verified_{day}.csv')
        meta = overlay.with_suffix('.json')
        if not overlay.exists() and not meta.exists():
            with overlay.open('x',newline='',encoding='utf-8-sig') as stream:
                writer = csv.writer(stream)
                writer.writerow(COLS)
                for (name,prize,i),n in sorted(verified.items()):
                    writer.writerow([day,name,prize,i,n,len(n),n[-2:],int(n[-2:]),'two-source-dated-table'])
            meta.write_text(json.dumps(dict(status='PASS',date=str(day),actual_rows=len(verified),
                                            expected_rows=len(verified),sources=list(sources.values()))))
        merge()
        if canonical(day) != verified:
            raise ValueError('Canonical verification failed')
    print(f'PASS {day} {len(verified)} numbers {len(expected)} matching cells')
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
