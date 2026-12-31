"""Send an email when a stock sync workflow fails.

Uses only the standard library, so it also works when the Python setup step
itself is what failed.
"""
import os
import re
import smtplib
import sys
from email.message import EmailMessage

SMTP_HOST = 'smtp.gmail.com'
SMTP_PORT = 465


def build_message(supplier, sender, recipient, run_url, is_test, reason=''):
    prefix = 'TEST - ' if is_test else ''
    msg = EmailMessage()
    msg['Subject'] = f'{prefix}ALERTĂ: stocul {supplier} nu s-a actualizat'
    msg['From'] = f'Automatizare Stoc <{sender}>'
    msg['To'] = recipient
    intro = 'Acesta este un test. Stocul nu a fost modificat.\n\n' if is_test else ''
    cause = f'Motiv: {reason}.\n' if reason else ''
    msg.set_content(
        f'{intro}'
        f'Sincronizarea automată a stocului {supplier} a eșuat.\n'
        f'{cause}'
        'Până la reparare, magazinul folosește ultimul fișier de stoc bun.\n\n'
        f'Detalii: {run_url}\n'
    )
    return msg


def main():
    # Google shows app passwords in groups of four; the spaces are not part of it.
    sender = os.environ.get('MAIL_USERNAME', '').strip()
    password = ''.join(os.environ.get('MAIL_PASSWORD', '').split())
    if not sender or not password:
        print('EROARE: lipsesc secretele MAIL_USERNAME sau MAIL_PASSWORD. Alerta nu a fost trimisa.')
        return 1
    msg = build_message(
        os.environ['SUPPLIER'], sender, os.environ['ALERT_TO'],
        os.environ['RUN_URL'], os.environ.get('IS_TEST') == 'true',
        os.environ.get('ALERT_REASON', ''))
    # Only yes/no answers are printed: the logs of this repository are public.
    print('MAIL_USERNAME arata ca o adresa de email:',
          bool(re.fullmatch(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]+', sender)))
    print('MAIL_PASSWORD arata ca o parola de aplicatie Google:',
          bool(re.fullmatch(r'[a-z]{16}', password)))
    stage = 'conectare'
    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as smtp:
            stage = 'salut'
            smtp.ehlo()
            stage = 'autentificare'
            smtp.login(sender, password)
            stage = 'trimitere'
            smtp.send_message(msg)
    except (smtplib.SMTPException, OSError) as e:
        print(f'EROARE: alerta nu a fost trimisa (etapa: {stage}): {e}')
        return 1
    print('Alerta a fost trimisa.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
