"""Foodie Games redeem code checker (for the booth staff).

Opens a small window where you type or paste a code from a player's proof
image. It tells you whether the code is real, shows the score and the date it
was earned, and lets you mark it as redeemed so the same proof can't be used
twice. Redeemed codes are kept in tools/redeemed_codes.csv next to this file.

    python3 tools/redeem_checker.py                     # open the window
    python3 tools/redeem_checker.py FG-XXXX-XXXX-XXXX   # check from the terminal
    python3 tools/redeem_checker.py --redeem FG-...     # check and mark redeemed
    python3 tools/redeem_checker.py --generate 42       # make a test code (score 42)

Needs only Python 3 (the window uses tkinter, which comes with Python from
python.org). Works offline.
"""
import csv
import datetime as dt
import hashlib
import random
import sys
from pathlib import Path

# Shared with main.py and docs/confirm/index.html: change all three together.
SECRET = 'foodie-games-xi2-2026'
ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'   # Crockford base32
EPOCH = dt.date(2026, 1, 1)
LOG = Path(__file__).resolve().parent / 'redeemed_codes.csv'


# ---------------------------------------------------------------------------
# The code itself (same maths as makeCode() in docs/confirm/index.html)
# ---------------------------------------------------------------------------
def _check_bits(payload):
    return int(hashlib.sha256(f'{SECRET}|code|{payload}'.encode()).hexdigest()[:5], 16)


def make_code(score, day, nonce):
    """40 bits of data (score, day, round id) + 20 check bits, as 12 characters."""
    payload = (min(score, 1023) << 30) | ((day & 0xFFF) << 18) | (nonce & 0x3FFFF)
    value = (payload << 20) | _check_bits(payload)
    text = ''.join(ALPHABET[(value >> (5 * i)) & 31] for i in reversed(range(12)))
    return f'FG-{text[:4]}-{text[4:8]}-{text[8:]}'


def normalise(code):
    """Accept lower case, spaces, missing dashes and the usual O/0, I/1 mix-ups."""
    text = code.strip().upper().replace('-', '').replace(' ', '')
    if text.startswith('FG'):
        text = text[2:]
    return text.translate(str.maketrans({'O': '0', 'I': '1', 'L': '1'}))


def check_code(code):
    """Return (ok, details). details is a dict when ok, else a reason string."""
    text = normalise(code)
    if len(text) != 12 or any(ch not in ALPHABET for ch in text):
        return False, 'Format salah: kode harus seperti FG-XXXX-XXXX-XXXX.'
    value = 0
    for ch in text:
        value = value * 32 + ALPHABET.index(ch)
    payload, check = value >> 20, value & 0xFFFFF
    if _check_bits(payload) != check:
        return False, 'Kode TIDAK VALID (bukan kode dari game ini, atau salah ketik).'
    score, day, nonce = payload >> 30, (payload >> 18) & 0xFFF, payload & 0x3FFFF
    earned = EPOCH + dt.timedelta(days=day)
    canonical = make_code(score, day, nonce)
    return True, {'code': canonical, 'score': score, 'date': earned, 'round': nonce}


# ---------------------------------------------------------------------------
# Redeemed list
# ---------------------------------------------------------------------------
def redeemed():
    """code -> time it was redeemed."""
    if not LOG.exists():
        return {}
    with LOG.open(newline='', encoding='utf-8') as f:
        return {row['code']: row['redeemed_at'] for row in csv.DictReader(f)}


def mark_redeemed(details, note=''):
    new = not LOG.exists()
    with LOG.open('a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(['code', 'redeemed_at', 'score', 'earned_on', 'note'])
        writer.writerow([details['code'], dt.datetime.now().strftime('%Y-%m-%d %H:%M'),
                         details['score'], details['date'].isoformat(), note])


def describe(details):
    return (f"Kode     : {details['code']}\n"
            f"Skor     : {details['score']}\n"
            f"Didapat  : {details['date'].strftime('%d %B %Y')}")


# ---------------------------------------------------------------------------
# Terminal use
# ---------------------------------------------------------------------------
def cli(args):
    if args[0] == '--generate':
        score = int(args[1]) if len(args) > 1 else random.randint(20, 60)
        day = (dt.date.today() - EPOCH).days
        print(make_code(score, day, random.randrange(1 << 18)))
        return 0
    redeem = args[0] == '--redeem'
    code = ' '.join(args[1:] if redeem else args)
    ok, details = check_code(code)
    if not ok:
        print('X ', details)
        return 1
    print('OK  Kode VALID\n' + describe(details))
    when = redeemed().get(details['code'])
    if when:
        print(f'!!  SUDAH DITUKAR pada {when}. Jangan beri hadiah lagi.')
        return 2
    if redeem:
        mark_redeemed(details)
        print('->  Ditandai sudah ditukar.')
    return 0


# ---------------------------------------------------------------------------
# Window
# ---------------------------------------------------------------------------
def gui():
    import tkinter as tk

    BG, PANEL, INK, HEAD, GOLD, GOOD, BAD, WARN = (
        '#1c0f0c', '#3a1f17', '#f6dfb8', '#fff1d6', '#f2b84b', '#7fd88a', '#ff8a7a', '#ffd166')
    root = tk.Tk()
    root.title('Foodie Games · Cek Kode Redeem')
    root.configure(bg=BG, padx=24, pady=24)
    root.minsize(520, 420)
    font = ('Menlo', 15)
    big = ('Menlo', 22, 'bold')

    tk.Label(root, text='CEK KODE REDEEM', bg=BG, fg=GOLD, font=('Menlo', 18, 'bold')).pack(anchor='w')
    tk.Label(root, text='Ketik atau tempel kode dari bukti pemain:', bg=BG, fg=INK, font=font).pack(anchor='w', pady=(12, 6))

    entry = tk.Entry(root, font=big, bg=PANEL, fg=HEAD, insertbackground=HEAD, relief='flat',
                     highlightthickness=3, highlightbackground='#140b0d', highlightcolor=GOLD, justify='center')
    entry.pack(fill='x', ipady=8)

    buttons = tk.Frame(root, bg=BG)
    buttons.pack(fill='x', pady=12)
    status = tk.Label(root, text='', bg=BG, fg=INK, font=('Menlo', 17, 'bold'), anchor='w', justify='left')
    status.pack(fill='x')
    info = tk.Label(root, text='', bg=PANEL, fg=HEAD, font=font, anchor='w', justify='left', padx=14, pady=12)
    info.pack(fill='x', pady=(8, 0))
    footer = tk.Label(root, text='', bg=BG, fg=INK, font=('Menlo', 12), anchor='w')
    footer.pack(fill='x', side='bottom', pady=(12, 0))

    current = {}

    def refresh_footer():
        footer.config(text=f'Sudah ditukar: {len(redeemed())} kode  ·  daftar: {LOG.name}')

    def check(_event=None):
        current.clear()
        redeem_button.config(state='disabled')
        ok, details = check_code(entry.get())
        if not ok:
            status.config(text='✗ ' + details, fg=BAD)
            info.config(text='')
            return
        info.config(text=describe(details))
        when = redeemed().get(details['code'])
        if when:
            status.config(text=f'⚠ SUDAH DITUKAR ({when}). Jangan beri hadiah lagi.', fg=WARN)
            return
        status.config(text='✓ KODE VALID. Belum ditukar.', fg=GOOD)
        current.update(details)
        redeem_button.config(state='normal')

    def redeem():
        if not current:
            return
        mark_redeemed(current)
        status.config(text='✓ Ditandai sudah ditukar. Berikan hadiahnya!', fg=GOOD)
        redeem_button.config(state='disabled')
        current.clear()
        refresh_footer()

    def clear():
        entry.delete(0, 'end')
        status.config(text='')
        info.config(text='')
        redeem_button.config(state='disabled')
        current.clear()
        entry.focus_set()

    style = dict(font=('Menlo', 14, 'bold'), relief='flat', padx=16, pady=8, cursor='hand2')
    tk.Button(buttons, text='Cek', command=check, bg=GOLD, fg=BG, activebackground='#ffd98a', **style).pack(side='left')
    redeem_button = tk.Button(buttons, text='Tandai sudah ditukar', command=redeem, state='disabled',
                              bg=INK, fg=BG, activebackground=HEAD, **style)
    redeem_button.pack(side='left', padx=10)
    tk.Button(buttons, text='Bersihkan', command=clear, bg=PANEL, fg=HEAD, activebackground=PANEL, **style).pack(side='left')

    entry.bind('<Return>', check)
    refresh_footer()
    entry.focus_set()
    root.mainloop()


if __name__ == '__main__':
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    gui()
