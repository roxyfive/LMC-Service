"""Colonna sonora originale e senza diritti per il video di Natale: carillon + pad caldo + campanelli, in Do maggiore, 68 bpm.
Uso: python musica.py out.wav [durata_secondi]   (sintesi con numpy, nessun campione esterno)"""
import sys
import wave

import numpy as np

SR = 44100
DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 92.0
BPM = 68
BEAT = 60 / BPM
rng = np.random.default_rng(7)


def nota(m):                       # numero MIDI -> Hz
    return 440.0 * 2 ** ((m - 69) / 12)


N = int(SR * DUR)
L = np.zeros(N, np.float32)
R = np.zeros(N, np.float32)


def aggiungi(sig, t0, pan=0.0, gain=1.0):
    i = int(t0 * SR)
    if i >= N:
        return
    s = sig[: N - i] * gain
    L[i:i + len(s)] += s * (1 - max(pan, 0))
    R[i:i + len(s)] += s * (1 + min(pan, 0))


def carillon(freq, dur=3.2, vel=1.0):
    """Timbro di carillon: parziali inarmonici con decadimento rapido sui più acuti."""
    t = np.arange(int(SR * dur)) / SR
    s = np.zeros_like(t)
    for k, (r, a, d) in enumerate([(1, 1.0, 1.6), (2.76, 0.42, 3.5), (5.40, 0.20, 6.0), (8.93, 0.08, 9.0)]):
        s += a * np.sin(2 * np.pi * freq * r * t + k) * np.exp(-t * d)
    att = np.minimum(t / 0.004, 1)
    return (s * att * 0.30 * vel).astype(np.float32)


def pad(freqs, dur, vel=1.0):
    """Pad caldo: tre voci per nota leggermente scordate, filtro passa-basso e attacco/rilascio lenti."""
    t = np.arange(int(SR * dur)) / SR
    s = np.zeros_like(t)
    for f in freqs:
        for det in (-0.004, 0.0, 0.004):
            ff = f * (1 + det)
            ph = 2 * np.pi * ff * t
            s += (np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.16 * np.sin(3 * ph)) / 3
    s /= max(len(freqs), 1)
    env = np.minimum(t / 1.8, 1) * np.minimum((dur - t) / 2.2, 1)
    # passa-basso semplice (media mobile) per ammorbidire
    k = 60
    s = np.convolve(s, np.ones(k) / k, mode="same")
    return (s * env * 0.34 * vel).astype(np.float32)


def basso(freq, dur):
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(t / 0.05, 1) * np.exp(-t * 0.5) * np.minimum((dur - t) / 0.4, 1)
    return (np.sin(2 * np.pi * freq * t) * env * 0.30).astype(np.float32)


def sonagli(dur=0.6, vel=1.0):
    t = np.arange(int(SR * dur)) / SR
    x = rng.standard_normal(len(t))
    # rumore in alta frequenza con tre "tintinnii"
    x = np.diff(x, prepend=0)
    env = np.exp(-t * 18) * np.minimum(t / 0.002, 1)
    return (x * env * 0.05 * vel).astype(np.float32)


# progressione: C - G/B - Am - F (2 battute da 4 tempi ciascuna), poi cadenza finale
ACCORDI = [
    ([48, 55, 60, 64, 67], [60, 64, 67, 71, 74, 71, 67, 64]),     # Cadd9
    ([43, 50, 59, 62, 67], [59, 62, 67, 71, 74, 71, 67, 62]),     # G/B
    ([45, 52, 57, 60, 64], [57, 60, 64, 69, 72, 69, 64, 60]),     # Am
    ([41, 48, 57, 60, 65], [57, 60, 65, 69, 72, 69, 65, 60]),     # Fmaj7
]
MISURA = 4 * BEAT
n_misure = int(DUR // MISURA)
for m in range(n_misure):
    t0 = m * MISURA
    if t0 > DUR - 7:
        break
    idx = (m // 2) % 4
    basi, arp = ACCORDI[idx]
    sezione = t0
    # intensità: intro leggera, crescendo a metà, culmine verso 70 s
    inten = 0.35 + 0.65 * min(max((sezione - 4) / 40, 0), 1)
    if sezione > 62:
        inten = min(1.25, 1.0 + (sezione - 62) / 30)
    if m % 2 == 0:
        aggiungi(pad([nota(x) for x in basi[1:]], 2 * MISURA + 0.6), t0, 0, 0.55 + 0.5 * inten)
        aggiungi(basso(nota(basi[0]), 2 * MISURA), t0, 0, 0.8 * min(inten, 1))
    # arpeggio di carillon: ottavi (due per tempo), alternando i canali
    if sezione >= 2.5:
        for j, mid in enumerate(arp):
            tt = t0 + j * BEAT / 2
            pan = -0.35 if j % 2 == 0 else 0.35
            aggiungi(carillon(nota(mid + (12 if sezione > 46 and j % 4 == 3 else 0))), tt, pan, 0.55 + 0.45 * inten)
    # tocco di sonagli sul primo e terzo tempo nella parte centrale
    if 20 < sezione < 78:
        for b in (0, 2):
            aggiungi(sonagli(), t0 + b * BEAT, 0.15 if b else -0.15, 0.5 * inten)

# motivo melodico (originale) dalla parte centrale: sale e ridiscende lentamente, a campanelli
MOTIVO = [(0, 76), (1.5, 74), (3, 72), (5, 67), (8, 69), (9.5, 72), (11, 76), (13, 79)]
for ciclo in range(0, int(DUR // (4 * MISURA))):
    base = ciclo * 4 * MISURA
    if base < 24 or base > DUR - 14:
        continue
    for off, mid in MOTIVO:
        aggiungi(carillon(nota(mid), 4.0, 1.0), base + off * BEAT, 0.0, 0.85 + 0.2 * min((base - 24) / 30, 1))

# finale: accordo di Do maggiore 9 che si apre + campanelli in alto
tf = DUR - 11.5
aggiungi(pad([nota(x) for x in (60, 64, 67, 71, 74, 79)], 11.5, 1.0), tf, 0, 1.3)
aggiungi(basso(nota(36), 9.5), tf, 0, 1.0)
for k, mid in enumerate([84, 83, 79, 76, 79, 83, 86, 88]):
    aggiungi(carillon(nota(mid), 5.0, 1.0), tf + 1.2 + k * 0.78, -0.3 + 0.08 * k, 0.9)

# riverbero: risposta all'impulso sintetica (rumore che decade), applicata in FFT
def riverbero(x, secondi=3.2, mix=0.32):
    n = int(SR * secondi)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * secondi / 5.2))
    ir[:int(SR * 0.012)] *= np.linspace(0, 1, int(SR * 0.012))
    ir = ir / np.sqrt((ir ** 2).sum())
    nfft = 1 << int(np.ceil(np.log2(len(x) + n)))
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)]
    return (1 - mix) * x + mix * y * 2.2


rngL, rngR = L.copy(), R.copy()
L = riverbero(L, 3.2, 0.34)
rng = np.random.default_rng(11)
R = riverbero(R, 3.4, 0.34)

# entrata e uscita morbide, normalizzazione dolce
fade_in = np.minimum(np.arange(N) / (SR * 2.0), 1)
fade_out = np.minimum((N - np.arange(N)) / (SR * 3.5), 1)
st = np.stack([L * fade_in * fade_out, R * fade_in * fade_out], 1)
st = st / max(np.abs(st).max(), 1e-6) * 0.80
st = np.tanh(st * 1.15) / np.tanh(1.15)
pcm = (st * 32767).astype(np.int16)
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("musica:", sys.argv[1], f"{DUR:.1f}s")
