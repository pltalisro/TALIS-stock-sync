"""Run the download script of one supplier and keep its error for the alert."""
import os
import subprocess
import sys

SCRIPTS = {
    'Actona': 'download_actona.py',
    'Unique': 'download_unique.py',
    'Obsession': 'download_script.py',
}


def main():
    result = subprocess.run([sys.executable, SCRIPTS[sys.argv[1]]],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(result.stdout)
    if result.returncode == 0:
        return 0
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    errors = [line for line in lines if line.startswith('Eroare')] or lines[-1:]
    reason = 'descărcarea de la furnizor a eșuat'
    if errors:
        reason += f' ({errors[-1][:300]})'
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
            f.write(f'reason={reason}\n')
    return 1


if __name__ == '__main__':
    sys.exit(main())
