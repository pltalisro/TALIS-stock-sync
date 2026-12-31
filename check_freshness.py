"""Fail when a supplier sync has had no successful run on main recently.

Catches the case in which a sync does not start at all, so it cannot send
its own alert.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

MAX_HOURS = 48
WORKFLOWS = {'Actona': 'actona_sync.yml', 'Unique': 'unique_sync.yml', 'Obsession': 'stoc_updater.yml'}


def last_success(workflow):
    url = (f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/"
           f"{workflow}/runs?branch=main&status=success&per_page=1")
    req = urllib.request.Request(url, headers={'Authorization': f"Bearer {os.environ['GITHUB_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        runs = json.load(resp)['workflow_runs']
    return datetime.fromisoformat(runs[0]['created_at'].replace('Z', '+00:00')) if runs else None


def main():
    now = datetime.now(timezone.utc)
    late = []
    for supplier, workflow in WORKFLOWS.items():
        done = last_success(workflow)
        hours = (now - done).total_seconds() / 3600 if done else None
        print(f'{supplier}: ultima rulare reusita {done}')
        if hours is None or hours > MAX_HOURS:
            late.append(f"{supplier} (ultima reușită: {done:%d.%m.%Y})" if done else f'{supplier} (nicio reușită)')
    if not late:
        return 0
    reason = f"nicio actualizare reușită în ultimele {MAX_HOURS} de ore: {', '.join(late)}"
    print(f'EROARE: {reason}')
    if os.environ.get('GITHUB_ENV'):
        with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as f:
            f.write(f'ALERT_REASON={reason}\n')
    return 1


if __name__ == '__main__':
    sys.exit(main())
