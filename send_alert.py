"""Send the alert email after all attempts to update a stock file failed.

Uses only the standard library, so it also works when the Python setup step
itself is what failed. The subject always contains SUBJECT_TAG: the mailbox
filter depends on it, so do not change it.
"""
import os
import re
import smtplib
import sys
from email.message import EmailMessage

SMTP_HOST = 'smtp.gmail.com'
SMTP_PORT = 465
SUBJECT_TAG = 'ALERTA GitHub stoc'
REPO_URL = 'https://github.com/pltalisro/TALIS-stock-sync'
DEBUG_DOC_URL = 'https://docs.google.com/document/d/1UhuEls5y6MDtzq18SVShL7QTYxyoLXEAM1xrCw_yBYs/edit'
GUIDE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ghid_reparare.txt')
WORKFLOWS = {'Actona': 'actona_sync.yml', 'Unique': 'unique_sync.yml', 'Obsession': 'stoc_updater.yml'}


def explain(reason):
    """Plain-language meaning of the most common errors."""
    text = reason.lower()
    if 'provocată intenționat' in text:
        return 'Este doar un test. Nu ai nimic de reparat.'
    # File problems first: their text holds product counts that could look like error codes.
    if 'fișier vechi' in text:
        return 'Furnizorul nu și-a mai actualizat fișierul. Întreabă-l de ce.'
    if any(k in text for k in ('a scăzut', 'au scăzut', 'este gol', 'nu au cod')):
        return ('Furnizorul a trimis un fișier care arată greșit, așa că nu l-am salvat. Întreabă-l dacă este corect. '
                'Dacă da, îl poți accepta manual (pașii sunt în ghidul de mai jos).')
    if 'http error 5' in text:
        return 'Serverul furnizorului are o defecțiune. Scrie-i furnizorului; de obicei nu avem ce repara noi.'
    if 'http error 4' in text:
        return 'Furnizorul refuză linkul. Probabil l-a schimbat sau ne-a oprit accesul. Cere-i linkul nou.'
    if any(k in text for k in ('authentication', '530', 'login', 'password')):
        return 'Furnizorul nu acceptă utilizatorul sau parola. Probabil au fost schimbate. Cere-i datele noi și pune-le în GitHub Secrets.'
    if any(k in text for k in ('timed out', 'timeout', 'refused', 'unreachable', 'name or service', 'resolution', 'reset')):
        return 'Nu ne putem conecta la serverul furnizorului. Întreabă furnizorul dacă serverul lui funcționează.'
    if any(k in text for k in ('no such file', '550')):
        return 'Fișierul de stoc nu mai este la locul lui pe serverul furnizorului. Întreabă-l unde l-a mutat.'
    return 'Cauza nu este una cunoscută. Dă textul de mai jos lui Claude.'


def load_guide():
    """The repair guide text; a missing file must never stop the alert."""
    try:
        with open(GUIDE_FILE, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return f'Ghidul nu a putut fi citit. Îl găsești aici: {DEBUG_DOC_URL}\n'


def build_supplier_alert(env):
    supplier = env['SUPPLIER']
    is_test = env.get('IS_TEST') == 'true'
    attempts = []
    for n in (1, 2, 3):
        time = env.get(f'TIME_{n}') or 'ora necunoscută'
        reason = env.get(f'REASON_{n}') or 'motiv necunoscut, vezi jurnalul rulării'
        attempts.append((n, time, reason))
    listing = '\n'.join(f'  {n}. {time} - {reason}' for n, time, reason in attempts)
    last_reason = attempts[-1][2]
    subject = f"{SUBJECT_TAG}: {'TEST - ' if is_test else ''}{supplier} nu s-a actualizat"
    interval = 'La test, pauza este de un minut în loc de 3 ore.' if is_test else 'Încercările au fost făcute la 3 ore una de alta.'
    body = f"""{'ACESTA ESTE UN TEST. Stocul nu a fost modificat.' + chr(10) + chr(10) if is_test else ''}CE S-A ÎNTÂMPLAT
Stocul {supplier} nu s-a putut actualiza. GitHub a încercat deja de 3 ori și a eșuat de fiecare dată.
Magazinul folosește în continuare ultimul stoc bun, deci unele cantități pot fi vechi.

CE S-A ÎNCERCAT
{listing}
{interval}

CE ÎNSEAMNĂ
{explain(last_reason)}

UNDE VEZI PROBLEMA
1. Deschide rularea: {env['RUN_URL']}
2. Apasă în stânga pe "incercarea_3".
3. Deschide pasul cu X roșu. Eroarea este pe ultimele rânduri.

CE POȚI FACE
- Pornire manuală: {REPO_URL}/actions/workflows/{WORKFLOWS[supplier]}
  Apasă "Run workflow", apoi butonul verde.
- Ghidul de reparare este mai jos, în acest email. Versiunea completă: {DEBUG_DOC_URL}
- GitHub încearcă din nou singur mâine.

TEXT DE COPIAT PENTRU CLAUDE
Stocul {supplier} din GitHub (pltalisro/TALIS-stock-sync) nu se actualizează după 3 încercări.
Ultima eroare: {last_reason}
Rularea: {env['RUN_URL']}
Citește întâi ghidul: {DEBUG_DOC_URL}
Găsește cauza și propune reparația. Nu pune nimic pe main fără aprobarea mea.
"""
    return subject, body


def build_monitor_alert(env):
    reason = env.get('ALERT_REASON') or 'verificarea zilnică nu a putut rula, vezi jurnalul'
    subject = f'{SUBJECT_TAG}: verificarea zilnică a găsit o problemă'
    body = f"""CE S-A ÎNTÂMPLAT
Verificarea zilnică a găsit o problemă: {reason}.
Magazinul folosește în continuare ultimul stoc bun, deci unele cantități pot fi vechi.

UNDE VEZI PROBLEMA
1. Rularea verificării: {env['RUN_URL']}
2. Toate rulările: {REPO_URL}/actions
   Dacă un furnizor nu are nicio rulare de azi sau de ieri, automatizarea lui nu mai pornește.
   Deschide-o din lista din stânga și apasă "Enable workflow", dacă apare butonul.

GHIDUL DE REPARARE
Este mai jos, în acest email. Versiunea completă: {DEBUG_DOC_URL}

TEXT DE COPIAT PENTRU CLAUDE
Verificarea zilnică a stocurilor din GitHub (pltalisro/TALIS-stock-sync) a găsit o problemă: {reason}.
Rularea: {env['RUN_URL']}
Citește întâi ghidul: {DEBUG_DOC_URL}
Găsește cauza și propune reparația. Nu pune nimic pe main fără aprobarea mea.
"""
    return subject, body


def main():
    env = os.environ
    subject, body = build_monitor_alert(env) if env.get('IS_MONITOR') == 'true' else build_supplier_alert(env)
    body += f"\n{'=' * 60}\n\n{load_guide()}"
    # Google shows app passwords in groups of four; the spaces are not part of it.
    sender = env.get('MAIL_USERNAME', '').strip()
    password = ''.join(env.get('MAIL_PASSWORD', '').split())
    if not sender or not password:
        print('EROARE: lipsesc secretele MAIL_USERNAME sau MAIL_PASSWORD. Alerta nu a fost trimisa.')
        return 1
    # Only yes/no answers are printed: the logs of this repository are public.
    print('MAIL_USERNAME arata ca o adresa de email:',
          bool(re.fullmatch(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]+', sender)))
    print('MAIL_PASSWORD arata ca o parola de aplicatie Google:',
          bool(re.fullmatch(r'[a-z]{16}', password)))
    stage = 'conectare'
    try:
        msg = EmailMessage()
        msg['Subject'] = subject
        msg['From'] = f'GitHub Stoc Talis <{sender}>'
        msg['To'] = env['ALERT_TO']
        msg.set_content(body)
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
            stage = 'autentificare'
            smtp.login(sender, password)
            stage = 'trimitere'
            smtp.send_message(msg)
    except (smtplib.SMTPException, OSError, ValueError) as e:
        print(f'EROARE: alerta nu a fost trimisa (etapa: {stage}): {e}')
        return 1
    print('Alerta a fost trimisa.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
