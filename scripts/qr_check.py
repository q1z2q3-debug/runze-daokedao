import sys, qrcode, numpy as np
from PIL import Image

def matrix(text):
    q = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1)
    q.add_data(text); q.make(fit=True)
    return np.array(q.get_matrix(), dtype=bool)

def check(path, text, border=4):
    im = np.array(Image.open(path).convert('L')) < 128
    m = matrix(text)
    n = m.shape[0]
    step = im.shape[0] / (n + 2 * border)
    ok = True
    for r in range(n):
        for c in range(n):
            y = int((r + border + 0.5) * step); x = int((c + border + 0.5) * step)
            if im[y, x] != m[r, c]: ok = False
    return ok

if __name__ == '__main__':
    pairs = [l.split('\t') for l in sys.stdin.read().strip().split('\n')]
    for p, t in pairs:
        print(('PASS ' if check(p, t) else 'FAIL ') + p)
