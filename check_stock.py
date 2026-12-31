"""Validate a freshly downloaded stock file before it is saved.

Compares the file in the working directory with the last saved version
(git HEAD). Exits with 1 and explains why when the file looks wrong, so the
last good file stays in place.
"""
import csv
import io
import os
import subprocess
import sys
from datetime import date, datetime

MIN_RATIO = 0.5        # rows / in-stock products must stay above 50% of last file
MAX_BAD_SHARE = 0.05   # share of rows with an unreadable stock value or no code
MAX_FILE_AGE_DAYS = 3  # only for suppliers that write a date in the file

SUPPLIERS = {
    'Actona': {'file': 'stoc_actona.csv', 'code': 0, 'stock': 2, 'header': True},
    'Unique': {'file': 'stoc_unique.csv', 'code': 0, 'stock': 1, 'header': True},
    'Obsession': {'file': 'stoc_obsession.csv', 'code': 1, 'stock': 2, 'header': False, 'date': 3},
}


def summarize(raw, cfg):
    rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig', errors='replace')), delimiter=';'))
    if cfg['header']:
        rows = rows[1:]
    in_stock = bad = 0
    dates = []
    for row in rows:
        try:
            if not row[cfg['code']].strip():
                raise ValueError('no code')
            in_stock += float(row[cfg['stock']].replace(',', '.')) > 0
        except (IndexError, ValueError):
            bad += 1
        if 'date' in cfg:
            try:
                dates.append(datetime.strptime(row[cfg['date']][:10], '%d.%m.%Y').date())
            except (IndexError, ValueError):
                pass
    return {'rows': len(rows), 'in_stock': in_stock, 'bad': bad, 'date': max(dates, default=None)}


def find_problems(new, old, today):
    if new['rows'] == 0:
        return ['fișierul primit este gol']
    problems = []
    if new['bad'] > new['rows'] * MAX_BAD_SHARE:
        problems.append(f"{new['bad']} din {new['rows']} rânduri nu au cod sau stoc care se poate citi")
    if old:
        if new['rows'] < old['rows'] * MIN_RATIO:
            problems.append(f"numărul de produse a scăzut de la {old['rows']} la {new['rows']}")
        if new['in_stock'] < old['in_stock'] * MIN_RATIO:
            problems.append(f"produsele cu stoc au scăzut de la {old['in_stock']} la {new['in_stock']}")
    if new['date'] and (today - new['date']).days > MAX_FILE_AGE_DAYS:
        problems.append(f"furnizorul a trimis un fișier vechi, din {new['date']:%d.%m.%Y}")
    return problems


def main():
    supplier = sys.argv[1]
    cfg = SUPPLIERS[supplier]
    if os.path.exists(cfg['file']):
        with open(cfg['file'], 'rb') as f:
            new = summarize(f.read(), cfg)
    else:
        new = {'rows': 0, 'in_stock': 0, 'bad': 0, 'date': None}
    saved = subprocess.run(['git', 'show', f"HEAD:{cfg['file']}"], capture_output=True)
    old = summarize(saved.stdout, cfg) if saved.returncode == 0 else None
    print(f'Fisier nou: {new}')
    print(f'Ultimul fisier salvat: {old}')

    problems = find_problems(new, old, date.today())
    if not problems:
        print('Verificare trecuta.')
        return 0
    reason = '; '.join(problems)
    # An empty file is never accepted, even when a person asks for it.
    if os.environ.get('ACCEPT_FILE') == 'true' and new['rows'] > 0:
        print(f'ATENTIE: acceptat manual, desi: {reason}')
        return 0
    print(f'EROARE: fisierul nu se salveaza: {reason}')
    if os.environ.get('GITHUB_ENV'):
        with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as f:
            f.write(f'ALERT_REASON={reason}\n')
    return 1


if __name__ == '__main__':
    sys.exit(main())
