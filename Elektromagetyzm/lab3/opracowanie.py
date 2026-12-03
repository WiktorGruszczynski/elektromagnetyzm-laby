"""Opracowanie wynikow cw. 3 (emisyjnosc w komorze GTEM, metoda uproszczona).

Badane urzadzenie: zegarek Garmin fenix 7X Pro (wersja Solar).
Skrypt:
  * czyta protokol lab3.xlsx (tylko biblioteka standardowa),
  * dodaje tlumiennosc przewodu (etykieta TESCOM, interpolacja ~ sqrt(f)),
  * liczy P_tot, e_oy oraz E_Hmax, E_Vmax dla d = 3 m i 10 m (wzory 37-52 z dodatku),
  * zapisuje wiersze tabel LaTeX (tabele/) i pliki .dat dla pgfplots (dane/).

Uruchomienie:  python3 opracowanie.py
"""
import cmath
import math
import os
import xml.etree.ElementTree as ET
import zipfile

KAT = os.path.dirname(os.path.abspath(__file__))

# ---- dane z protokolu (lab3.xlsx, kolumny M-O) ----
B = 0.30        # odleglosc septum od dna komory [m]
A2 = 0.23       # szerokosc komory 2a [m]
G = 0.06        # odleglosc septum od bocznej sciany [m]
# Wysokosci zrodla nad dnem nie zapisano w protokole -> srodek przestrzeni pomiarowej.
Y0 = B / 2      # [m]  (kalibracja: zmien, jesli znana jest zmierzona wartosc)
X0 = 0.0        # BU na osi komory [m]
ZC = 50.0       # impedancja wejscia komory / odbiornika [Ohm]
H_BU = 0.8      # wysokosc BU nad plaszczyzna odniesienia [m]
HA = [1.0 + 0.1 * i for i in range(31)]   # wysokosc anteny 1..4 m co 10 cm

# Etykieta przewodu TESCOM (zdjecie rys/kabel.jpg): f [MHz] -> tlumiennosc [dB]
KABEL = {900: 0.788, 1750: 1.082, 1850: 1.134, 2450: 1.340, 5750: 1.979}

# Poziomy dopuszczalne kl. B [dBuV/m] (tab. 1 instrukcji): d -> (30-230, 230-1000 MHz)
LIMIT = {3: (40.0, 47.0), 10: (30.0, 37.0)}

POLOZENIA = ('xx', 'xy', 'xz')


# ---------------------------------------------------------------- odczyt xlsx
def arkusz(sciezka):
    """Zwraca slownik {adres_komorki: wartosc_tekstowa} pierwszego arkusza."""
    ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    with zipfile.ZipFile(sciezka) as z:
        ss = [''.join(t.text or '' for t in si.iter('{%s}t' % ns['m']))
              for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si', ns)]
        root = ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    kom = {}
    for c in root.iter('{%s}c' % ns['m']):
        v = c.find('m:v', ns)
        if v is None:
            continue
        kom[c.get('r')] = ss[int(v.text)] if c.get('t') == 's' else v.text
    return kom


def kolumna(kom, lit, w0, n=10):
    return [float(kom[f'{lit}{w}']) for w in range(w0, w0 + n)]


# ---------------------------------------------------------------- obliczenia
def kabel_c():
    """Wspolczynnik c w L = c*sqrt(f) dopasowany MNK do etykiety (prosta przez 0)."""
    return sum(l * math.sqrt(f) for f, l in KABEL.items()) / sum(KABEL)


def j0(x):
    """Funkcja Bessela rzedu 0 z szeregu (49)."""
    s, wyraz = 1.0, 1.0
    for k in range(1, 40):
        wyraz *= -(x / 2) ** 2 / k ** 2
        s += wyraz
    return s


def eoy(y=Y0, x=X0, a=A2 / 2, b=B, g=G, zc=ZC, mmax=99):
    """Natezenie pola dla 1 W na wejsciu komory, wzor (48) [sqrt(Ohm)/m]."""
    s = 0.0
    for m in range(1, mmax + 1, 2):
        q = m * math.pi / (2 * a)
        # cosh(q*y)/sinh(q*b) liczone przez exp, zeby nie przepelnic dla duzych m
        r = (math.exp(q * (y - b)) + math.exp(-q * (y + b))) / (1 - math.exp(-2 * q * b))
        s += r * math.cos(q * x) * math.sin(m * math.pi / 2) * j0(q * g)
    return 2 / a * math.sqrt(zc) * s


def sf_max(f, d, hbu=H_BU):
    """Najwieksze |SF_H| i |SF_V| (wzory 39, 43, 44) po wysokosci anteny 1-4 m."""
    k = math.pi * f / 150
    sh = sv = 0.0
    for ha in HA:
        r1 = math.hypot(d, ha - hbu)
        r2 = math.hypot(d, ha + hbu)
        e1, e2 = cmath.exp(-1j * k * r1), cmath.exp(-1j * k * r2)
        sh = max(sh, abs(e1 / r1 - e2 / r2))
        sv = max(sv, d * d * abs(e1 / r1 ** 3 + e2 / r2 ** 3))
    return sh, sv


def fp(f, d, hbu=H_BU):
    """Funkcje przejscia FP_h, FP_v [dB] zgodne z (51), (52): 20log(60 k0 |SF|) - 10log(Zc)."""
    k = math.pi * f / 150
    sh, sv = sf_max(f, d, hbu)
    return (20 * math.log10(60 * k * sh) - 10 * math.log10(ZC),
            20 * math.log10(60 * k * sv) - 10 * math.log10(ZC))


def limit(f, d):
    lo, hi = LIMIT[d]
    return lo if f <= 230 else hi


# ---------------------------------------------------------------- formatowanie
def pl(x, nd=2, znak=False):
    s = f'{x:+.{nd}f}' if znak else f'{x:.{nd}f}'
    return s.replace('.', '{,}').replace('-', '$-$').replace('+', '$+$')


def zapisz(nazwa, wiersze):
    with open(os.path.join(KAT, nazwa), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(wiersze) + '\n')


def main():
    kom = arkusz(os.path.join(KAT, 'lab3.xlsx'))
    assert (float(kom['N8']), float(kom['N9'])) == (B * 100, A2 * 100)

    # pomiar wstepny: (f, U) dla trzech polozen, wiersze 4, 19, 34
    wst = {p: list(zip(kolumna(kom, 'D', w), kolumna(kom, 'E', w)))
           for p, w in zip(POLOZENIA, (4, 19, 34))}
    # pomiar koncowy QP: (f_wst, f_dostr, U), wiersze 3, 19, 34
    kon = {p: list(zip(kolumna(kom, 'I', w), kolumna(kom, 'J', w), kolumna(kom, 'K', w)))
           for p, w in zip(POLOZENIA, (3, 19, 34))}
    czest = [r[0] for r in kon['xx']]
    for p in POLOZENIA:   # w kazdym polozeniu te same czestotliwosci, w tej samej kolejnosci
        assert [r[0] for r in kon[p]] == czest, p
        for f, fd, _ in kon[p]:   # dostrajanie mialo byc w zakresie +-50 kHz
            if abs(fd - f) > 0.05 + 1e-9:
                print(f'UWAGA {p}: {f} MHz dostrojono do {fd} MHz ({(fd - f) * 1000:+.0f} kHz)')

    # --- tabela pomiaru wstepnego
    zapisz('tabele/t_wstepny.tex', [
        f'{i + 1} & ' + ' & '.join(f'{pl(wst[p][i][0])} & {pl(wst[p][i][1])}' for p in POLOZENIA) + r' \\'
        for i in range(10)])
    for p in POLOZENIA:
        zapisz(f'dane/wst_{p}.dat', ['f U'] + [f'{f:.2f} {u:.2f}' for f, u in wst[p]])
    wst_all = [u for p in POLOZENIA for _, u in wst[p]]
    print(f'wstepny: U = {min(wst_all):.2f} .. {max(wst_all):.2f} dBuV')

    # --- tabela pomiaru koncowego (sortowanie po f)
    idx = sorted(range(10), key=lambda i: czest[i])
    zapisz('tabele/t_koncowy.tex', [
        f'{pl(czest[i])} & ' + ' & '.join(
            f'{pl(kon[p][i][1])}{"$^{*}$" if abs(kon[p][i][1] - czest[i]) > 0.05 + 1e-9 else ""} & {pl(kon[p][i][2])}'
            for p in POLOZENIA) + r' \\'
        for i in idx])
    kon_all = [r[2] for p in POLOZENIA for r in kon[p]]
    rozrzut = max(max(kon[p][i][2] for p in POLOZENIA) - min(kon[p][i][2] for p in POLOZENIA) for i in range(10))
    print(f'koncowy QP: U = {min(kon_all):.2f} .. {max(kon_all):.2f} dBuV, '
          f'max rozrzut miedzy polozeniami {rozrzut:.2f} dB')

    # --- przewod
    c = kabel_c()
    print(f'przewod: L = {c:.5f} * sqrt(f[MHz]) dB; reszty etykiety: ' +
          ', '.join(f'{f}:{l - c * math.sqrt(f):+.3f}' for f, l in KABEL.items()))

    # --- e_oy i wrazliwosc na y0
    e = eoy()
    e_tem = math.sqrt(ZC) / B
    print(f'e_oy = {e:.3f} sqrt(Ohm)/m (TEM (50): {e_tem:.3f}); 20log(e_oy/sqrt(Zc)) = '
          f'{20 * math.log10(e / math.sqrt(ZC)):.2f} dB')
    for y in (0.10, 0.12, 0.15, 0.18, 0.20):
        print(f'   y0 = {y:.2f} m -> e_oy = {eoy(y):.3f}, '
              f'zmiana E = {-20 * math.log10(eoy(y) / e):+.2f} dB')
    korekta_e = 20 * math.log10(e / math.sqrt(ZC))

    # --- moc i natezenie pola
    w_moc, w_pole, dat = [], {3: [], 10: []}, {3: ['f EH EV L'], 10: ['f EH EV L']}
    przyklad = None
    for i in idx:
        f = czest[i]
        lk = c * math.sqrt(f)
        u_kor = [kon[p][i][2] + lk for p in POLOZENIA]                 # dBuV
        p_w = [(10 ** (u / 20) * 1e-6) ** 2 / ZC for u in u_kor]       # W, wzor (37)
        ptot = sum(p_w)                                                # W, wzor (38)
        ptot_dbpw = 10 * math.log10(ptot / 1e-12)
        w_moc.append(f'{pl(f)} & {pl(lk)} & ' + ' & '.join(pl(u) for u in u_kor) +
                     f' & {pl(ptot * 1e12)} & {pl(ptot_dbpw)} \\\\')
        for d in (3, 10):
            k = math.pi * f / 150
            sh, sv = sf_max(f, d)
            emax = 60 * k / e * math.sqrt(ptot)                        # V, wzor (45)
            eh = 20 * math.log10(emax * sh * 1e6)                      # dBuV/m, (40), (46)
            ev = 20 * math.log10(emax * sv * 1e6)                      # (41), (47)
            fph, fpv = fp(f, d)
            # kontrola: droga przez funkcje przejscia (51), (52) daje to samo
            assert abs(eh - (ptot_dbpw + fph - korekta_e)) < 1e-6
            assert abs(ev - (ptot_dbpw + fpv - korekta_e)) < 1e-6
            lim = limit(f, d)
            emx = max(eh, ev)
            ocena = 'tak' if emx < lim else 'nie'
            w_pole[d].append(f'{pl(f)} & {pl(fph)} & {pl(fpv)} & {pl(eh)} & {pl(ev)} & '
                             f'{pl(lim, 0)} & {pl(emx - lim, znak=True)} & {ocena} \\\\')
            dat[d].append(f'{f:.2f} {eh:.2f} {ev:.2f} {lim:.0f}')
            if i == 0 and d == 3:
                przyklad = dict(f=f, lk=lk, u=[kon[p][i][2] for p in POLOZENIA], u_kor=u_kor,
                                p_w=p_w, ptot=ptot, ptot_dbpw=ptot_dbpw, k=k, sh=sh, sv=sv,
                                emax=emax, eh=eh, ev=ev, fph=fph, fpv=fpv)
            print(f'{f:7.2f} MHz d={d:2d}: Ptot={ptot_dbpw:5.2f} dBpW EH={eh:5.2f} EV={ev:5.2f} '
                  f'L={lim:.0f} -> {emx - lim:+.2f} dB')
    zapisz('tabele/t_moc.tex', w_moc)
    for d in (3, 10):
        zapisz(f'tabele/t_pole_{d}m.tex', w_pole[d])
        zapisz(f'dane/pole_{d}m.dat', dat[d])

    print('\nprzyklad obliczen:')
    for k_, v in przyklad.items():
        print(f'  {k_} = {v}')

    # --- kontrola funkcji przejscia z tablica 1 dodatku (h_BU = 0,8 m)
    tab1 = {100: (18.05, 18.52, 5.657, 10.69), 300: (30.36, 25.89, 20.11, 19.22),
            500: (33.74, 33.19, 24.82, 23.08), 700: (37.37, 19.96, 27.95, 26.91),
            900: (39.88, 27.52, 30.13, 29.46)}
    w_fp = []
    for f, t in tab1.items():
        wl = fp(f, 3) + fp(f, 10)
        wl = (wl[0], wl[1], wl[2], wl[3])
        w_fp.append(f'{f} & ' + ' & '.join(f'{pl(a)} & {pl(b_)}' for a, b_ in zip(wl, t)) + r' \\')
        print(f'FP {f}: ' + ' '.join(f'{a:6.2f}/{b_:6.2f}' for a, b_ in zip(wl, t)))
    zapisz('tabele/t_fp.tex', w_fp)

    # ciagle funkcje przejscia do wykresu (co 10 MHz)
    zapisz('dane/fp.dat', ['f FPh3 FPv3 FPh10 FPv10'] +
           [f'{f} ' + ' '.join(f'{x:.3f}' for x in fp(f, 3) + fp(f, 10)) for f in range(30, 1001, 10)])

    # szybkie samokontrole
    assert abs(j0(2.404825557695773)) < 1e-9
    assert abs(fp(100, 3)[0] - 18.05) < 0.01 and abs(fp(500, 10)[1] - 23.08) < 0.01


if __name__ == '__main__':
    main()
