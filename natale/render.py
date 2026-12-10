"""Video di Natale per La Music Company Service: 90 secondi, verticale 1080x1920, 30 fps.
Foto e clip reali del team, movimenti di macchina con profondità (parallasse), carosello di foto in 3D, titoli con scritte in rilievo,
neve, luci dorate, logo iniziale e finale, voce narrante (ElevenLabs, voce Thomas) e musica originale.

Uso:
  python natale/render.py anteprima 2.5 20 40      salva fotogrammi di prova in natale/anteprime/
  python natale/render.py video natale/uscita/video.mp4   rende tutto (usa tutti i processori)
"""
import math
import subprocess
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

cv2.setNumThreads(1)
AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent
FOTO = ROOT / "foto" / "organizzate"
FONTS = ROOT / "backend" / "kit_assets" / "fonts"
W, H, FPS, DUR = 1080, 1920, 30, 90.0
NFR = int(DUR * FPS)
OFFSET_VOCE = 6.0                                    # la narrazione parte a 6 s (dopo il logo iniziale)

# ------------------------------------------------------------------------------------------------ utilità


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def ease_out(u):
    u = clamp(u)
    return 1 - (1 - u) ** 3


def font(nome, size):
    return ImageFont.truetype(str(FONTS / nome), size)


def percorso(sigla):
    tab = {"g": "galleria/galleria-{:02d}.jpg", "h": "hero/hero-{:02d}.jpg", "i": "installazioni/installazione-{:02d}.jpg"}
    return FOTO / tab[sigla[0]].format(int(sigla[1:]))


# ------------------------------------------------------------------------------------------------ montaggio (tempi in secondi)
# Le frasi della voce (inizio, fine) già spostate di OFFSET_VOCE.
FRASI = [(0.00, 5.79), (7.40, 16.13), (17.51, 24.69), (26.36, 30.41), (31.95, 38.95), (40.56, 47.46), (49.12, 58.41), (60.17, 65.46)]
FRASI = [(a + OFFSET_VOCE, b + OFFSET_VOCE) for a, b in FRASI]
DIDASCALIE = [
    ["C'è una magia che nasce prima della musica.", "Prima degli applausi.", "Prima che le luci si accendano."],
    ["Nasce in un palco ancora vuoto,", "quando qualcuno prepara tutto, con mani sicure e il cuore acceso,", "perché la tua serata sia perfetta."],
    ["Notti lunghe.", "Cavi, riflettori, casse da portare in spalla.", "Sguardi che non hanno bisogno di parole."],
    ["Sono Pasquale e la sua squadra:", "La Music Company Service."],
    ["Perché un evento non è fatto di luci e di suoni.", "È fatto di emozioni.", "E le emozioni si costruiscono insieme."],
    ["Grazie a chi ci ha scelti.", "Grazie a chi ci ha creduto.", "Grazie a chi ci ha fatto sentire parte della sua festa."],
    ["Ora il palco si spegne, per un attimo,", "e il Natale accende le luci più belle:", "quelle di casa, quelle dei sorrisi,", "quelle delle persone che amiamo."],
    ["Da Pasquale, e da tutto il team:"],
]


def tempi_didascalie():
    out = []
    for (a, b), righe in zip(FRASI, DIDASCALIE):
        tot = sum(len(r) for r in righe)
        t = a
        for r in righe:
            d = (b - a) * len(r) / tot
            out.append((r, t, t + d))
            t += d
    return out


# tipo: clip | foto | carta (foto in cornice 3D su sfondo sfocato) | carosello | finale ; s = inizio, f = durata della dissolvenza d'ingresso
SHOTS = [
    dict(k="clip", src="video-04", s=6.0, f=0.9, c0=17.0, look="rosso", zoom=(1.0, 1.10), pan=((0, 0), (0.3, -0.2))),
    dict(k="foto", src="h03", s=13.4, f=0.9, zoom=(1.02, 1.17), pan=((-0.6, 0.3), (0.5, -0.3))),
    dict(k="foto", src="i02", s=17.9, f=0.9, zoom=(1.18, 1.03), pan=((0.5, 0.2), (-0.4, -0.2))),
    dict(k="foto", src="g06", s=22.7, f=0.9, zoom=(1.03, 1.18), pan=((0.0, 0.5), (0.1, -0.2))),
    dict(k="clip", src="video-06", s=26.6, f=0.7, c0=5.0, look="neutro", zoom=(1.0, 1.08), pan=((0, 0), (0, 0.2))),
    dict(k="clip", src="video-01", s=31.7, f=0.9, c0=10.0, look="caldo", zoom=(1.0, 1.10), pan=((0, 0.2), (0, 0))),
    dict(k="carosello", src="video-03", s=36.9, f=0.9, c0=2.0),
    dict(k="foto", src="g04", s=45.7, f=0.9, zoom=(1.04, 1.16), pan=((-0.4, -0.2), (0.4, 0.2))),
    dict(k="foto", src="g12", s=49.2, f=0.8, zoom=(1.16, 1.03), pan=((0.3, 0.3), (-0.3, -0.3))),
    dict(k="foto", src="g11", s=52.1, f=0.8, zoom=(1.03, 1.16), pan=((-0.5, 0.0), (0.4, 0.1))),
    dict(k="foto", src="i07", s=54.5, f=1.0, zoom=(1.03, 1.18), pan=((0.2, 0.5), (-0.2, -0.3))),
    dict(k="carta", src="h01", s=58.4, f=0.9, zoom=(1.0, 1.10), pan=((-0.3, 0), (0.3, 0))),
    dict(k="foto", src="i05", s=61.8, f=0.9, zoom=(1.03, 1.17), pan=((0.3, 0.4), (-0.2, -0.2))),
    dict(k="foto", src="g13", s=65.4, f=1.1, zoom=(1.0, 1.12), pan=((0.0, 0.3), (0.0, -0.3)), buio=(66.0, 73.5)),
    dict(k="clip", src="video-03", s=73.0, f=1.2, c0=0.0, look="rosso", zoom=(1.0, 1.06), pan=((0, 0), (0, 0)), buio=(73.0, 90.0)),
]


def finestre():
    """Per ogni scena: (inizio visibile, fine) — la scena resta sotto la successiva finché questa non è del tutto entrata."""
    out = []
    for i, sh in enumerate(SHOTS):
        fine = SHOTS[i + 1]["s"] + SHOTS[i + 1]["f"] if i + 1 < len(SHOTS) else DUR + 1
        out.append((sh["s"], fine))
    return out


FIN = finestre()
TD = tempi_didascalie()

# ------------------------------------------------------------------------------------------------ risorse (cache per processo)
_FOTO, _CAPS, _SPR = {}, {}, {}


def carica_foto(sig):
    if sig not in _FOTO:
        im = Image.open(percorso(sig)).convert("RGB")
        w, h = im.size
        s = max(W / w, H / h)
        base = np.asarray(im.resize((int(math.ceil(w * s)), int(math.ceil(h * s))), Image.LANCZOS))
        # profondità finta: centro e parte bassa più vicini; serve alla parallasse
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        prof = 0.55 * np.exp(-(((xx - W / 2) / (W * 0.45)) ** 2 + ((yy - H * 0.52) / (H * 0.40)) ** 2)) + 0.45 * (yy / H)
        _FOTO[sig] = (base, im, prof.astype(np.float32))
    return _FOTO[sig]


def frame_clip(nome, t_src):
    cap, ultimo = _CAPS.get(nome, (None, -10))
    if cap is None:
        cap = cv2.VideoCapture(str(FOTO / "video" / f"{nome}.mp4"))
        _CAPS[nome] = (cap, -10)
        ultimo = -10
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    idx = int(t_src * fps) % max(n - 1, 1)
    if idx == ultimo + 1:
        ok, fr = cap.read()
    elif idx == ultimo:
        ok, fr = True, _CAPS[nome + "_last"]
    else:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = cap.read()
    if not ok:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, fr = cap.read()
        idx = 0
    _CAPS[nome] = (cap, idx)
    _CAPS[nome + "_last"] = fr
    fr = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
    if fr.shape[1] != W or fr.shape[0] != H:
        s = max(W / fr.shape[1], H / fr.shape[0])
        fr = cv2.resize(fr, (int(fr.shape[1] * s) + 1, int(fr.shape[0] * s) + 1), interpolation=cv2.INTER_CUBIC)
        y0, x0 = (fr.shape[0] - H) // 2, (fr.shape[1] - W) // 2
        fr = fr[y0:y0 + H, x0:x0 + W]
    return fr


def vista(base, zoom, pan):
    """Finestra di macchina su un'immagine più grande dello schermo: zoom e spostamento normalizzati (-1..1)."""
    bh, bw = base.shape[:2]
    vw, vh = W / zoom, H / zoom
    cx = bw / 2 + pan[0] * (bw - vw) / 2
    cy = bh / 2 + pan[1] * (bh - vh) / 2
    cx = clamp(cx, vw / 2, bw - vw / 2)
    cy = clamp(cy, vh / 2, bh - vh / 2)
    M = np.array([[zoom, 0, -zoom * (cx - vw / 2)], [0, zoom, -zoom * (cy - vh / 2)]], np.float32)
    return cv2.warpAffine(base, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


_GRIGLIA = {}


def parallasse(img, prof, ampiezza):
    """Sposta i pixel in orizzontale in proporzione alla profondità: dà l'effetto di una macchina che gira attorno al soggetto."""
    if "xy" not in _GRIGLIA:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _GRIGLIA["xy"] = (xx, yy)
    xx, yy = _GRIGLIA["xy"]
    return cv2.remap(img, xx + (prof - 0.5) * ampiezza, yy + (prof - 0.5) * ampiezza * 0.35, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def scena_foto(sh, u, t):
    base, _, prof = carica_foto(sh["src"])
    z = sh["zoom"][0] + (sh["zoom"][1] - sh["zoom"][0]) * smooth(u)
    pan = (sh["pan"][0][0] + (sh["pan"][1][0] - sh["pan"][0][0]) * smooth(u), sh["pan"][0][1] + (sh["pan"][1][1] - sh["pan"][0][1]) * smooth(u))
    fr = vista(base, z, pan)
    return parallasse(fr, prof, 34 * math.sin(u * math.pi * 0.9 + 0.2) * (1 if sh["pan"][1][0] >= sh["pan"][0][0] else -1))


def scena_clip(sh, u, t):
    fr = frame_clip(sh["src"], sh["c0"] + (t - sh["s"]))
    z = sh["zoom"][0] + (sh["zoom"][1] - sh["zoom"][0]) * smooth(u)
    pan = (sh["pan"][0][0] + (sh["pan"][1][0] - sh["pan"][0][0]) * u, sh["pan"][0][1] + (sh["pan"][1][1] - sh["pan"][0][1]) * u)
    big = cv2.copyMakeBorder(fr, 120, 120, 90, 90, cv2.BORDER_REFLECT)
    return vista(big, z, pan)


def scena_carta(sh, u, t):
    """Foto orizzontale: sullo sfondo la stessa foto sfocata e scura, davanti la foto come una carta che si inclina nello spazio."""
    _, im, _ = carica_foto(sh["src"])
    base, _, _ = carica_foto(sh["src"])
    sfondo = cv2.GaussianBlur(vista(base, 1.15, (0.0, 0.0)), (0, 0), 28)
    sfondo = (sfondo * 0.42).astype(np.uint8)
    arr = np.asarray(im)
    cw = int(W * 0.94)
    ch = int(cw * arr.shape[0] / arr.shape[1])
    tex = cv2.resize(arr, (cw, ch), interpolation=cv2.INTER_AREA)
    tex = cv2.copyMakeBorder(tex, 7, 7, 7, 7, cv2.BORDER_CONSTANT, value=(236, 205, 150))
    ch2, cw2 = tex.shape[:2]
    rot = (-0.34 + 0.50 * smooth(u))
    zoom = 1.0 + 0.10 * smooth(u)
    f = 2200.0
    pts = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = sx * cw2 / 2 * zoom, sy * ch2 / 2 * zoom
        xr = x * math.cos(rot)
        zz = x * math.sin(rot)
        k = f / (f + zz)
        pts.append((W / 2 + xr * k, H * 0.46 + y * k + 18 * math.sin(t * 0.9)))
    src = np.float32([[0, 0], [cw2, 0], [cw2, ch2], [0, ch2]])
    Mx = cv2.getPerspectiveTransform(src, np.float32(pts))
    capa = cv2.warpPerspective(tex, Mx, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    mask = cv2.warpPerspective(np.full((ch2, cw2), 255, np.uint8), Mx, (W, H), flags=cv2.INTER_LINEAR)
    ombra = cv2.GaussianBlur(np.roll(np.roll(mask, 40, 0), 24, 1), (0, 0), 30)
    out = (sfondo.astype(np.float32) * (1 - 0.55 * ombra[..., None] / 255.0))
    m3 = (mask.astype(np.float32) / 255.0)[..., None]
    out = out * (1 - m3) + capa.astype(np.float32) * m3
    return np.clip(out, 0, 255).astype(np.uint8)


_CARD = {}


def scena_carosello(sh, u, t):
    """Cinque foto che girano come una giostra nello spazio, davanti a luci rosse sfocate."""
    sfondo = frame_clip(sh["src"], sh["c0"] + (t - sh["s"]) * 0.8)
    sfondo = cv2.GaussianBlur(sfondo, (0, 0), 22)
    out = np.clip(sfondo.astype(np.float32) * 0.85, 0, 255)
    sigle = ["i08", "g14", "i06", "g03", "i04"]
    cw, ch = 500, 750
    ang0 = 0.55 * (t - sh["s"]) + 0.2
    R, D, F = 540.0, 2150.0, 2050.0
    cart = []
    for i, sg in enumerate(sigle):
        if sg not in _CARD:
            im = Image.open(percorso(sg)).convert("RGB")
            tex = np.asarray(im.resize((cw, ch), Image.LANCZOS))
            _CARD[sg] = cv2.copyMakeBorder(tex, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=(240, 208, 150))
        th = ang0 + 2 * math.pi * i / len(sigle)
        X, Z = R * math.sin(th), R * math.cos(th)
        cart.append((Z, i, th, X))
    # cavalleria di profondità: prima le più lontane
    ent = smooth((t - sh["s"]) / 1.2)
    for Z, i, th, X in sorted(cart):
        tex = _CARD[sigle[i]]
        h2, w2 = tex.shape[:2]
        yo = -60 + 28 * math.sin(t * 1.1 + i)
        # ruota intorno all'asse verticale: la carta guarda sempre verso l'esterno della giostra
        pts = []
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            lx, ly = sx * w2 / 2 * (0.8 + 0.2 * ent), sy * h2 / 2 * (0.8 + 0.2 * ent)
            if math.cos(th) < 0:
                lx = -lx
            xr = lx * math.cos(th) + X
            zr = -lx * math.sin(th) + Z
            k = F / (D - zr)
            pts.append((W / 2 + xr * k, H * 0.44 + (ly + yo) * k))
        src = np.float32([[0, 0], [w2, 0], [w2, h2], [0, h2]])
        Mx = cv2.getPerspectiveTransform(src, np.float32(pts))
        capa = cv2.warpPerspective(tex, Mx, (W, H), flags=cv2.INTER_LINEAR)
        mask = cv2.warpPerspective(np.full((h2, w2), 255, np.uint8), Mx, (W, H), flags=cv2.INTER_LINEAR)
        lum = 0.45 + 0.55 * (Z + R) / (2 * R)
        m3 = (mask.astype(np.float32) / 255.0)[..., None] * (0.35 + 0.65 * ent)
        sh_ = cv2.GaussianBlur(np.roll(mask, 30, 0), (0, 0), 24).astype(np.float32)[..., None] / 255.0
        out = out * (1 - 0.45 * sh_ * (0.4 + 0.6 * ent))
        out = out * (1 - m3) + capa.astype(np.float32) * lum * m3
    return np.clip(out, 0, 255).astype(np.uint8)


RENDER = {"foto": scena_foto, "clip": scena_clip, "carta": scena_carta, "carosello": scena_carosello}

# ------------------------------------------------------------------------------------------------ colore e luce
_LUT = {}


def lut(nome):
    if nome not in _LUT:
        x = np.arange(256) / 255.0
        s = x + 0.20 * (x - 0.5) * (1 - np.abs(2 * x - 1)) * 1.6        # curva a S morbida
        s = np.clip(0.025 + 0.97 * s, 0, 1)
        r, g, b = s.copy(), s.copy(), s.copy()
        if nome == "caldo":
            r, b = np.clip(r * 1.06, 0, 1), np.clip(b * 0.92, 0, 1)
        elif nome == "rosso":
            r, g, b = np.clip(r * 1.08, 0, 1), np.clip(g * 0.88, 0, 1), np.clip(b * 0.9, 0, 1)
        else:
            r, b = np.clip(r * 1.03, 0, 1), np.clip(b * 0.97, 0, 1)
        _LUT[nome] = np.stack([(r * 255).astype(np.uint8), (g * 255).astype(np.uint8), (b * 255).astype(np.uint8)], 1)
    return _LUT[nome]


def grading(img, nome):
    t = lut(nome)
    return np.stack([cv2.LUT(img[..., 0], t[:, 0]), cv2.LUT(img[..., 1], t[:, 1]), cv2.LUT(img[..., 2], t[:, 2])], -1)


def bagliore(img_f, forza=0.55):
    piccolo = cv2.resize(img_f, (W // 6, H // 6), interpolation=cv2.INTER_AREA)
    luce = np.clip(piccolo - 150, 0, None)
    luce = cv2.GaussianBlur(luce, (0, 0), 9)
    luce2 = cv2.GaussianBlur(luce, (0, 0), 20)
    return cv2.resize(luce + luce2 * 0.7, (W, H), interpolation=cv2.INTER_LINEAR) * forza


_VIGN = {}


def vignetta():
    if "v" not in _VIGN:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.66)) ** 2)
        _VIGN["v"] = (1 - 0.62 * np.clip(d - 0.35, 0, 1) ** 1.5)[..., None].astype(np.float32)
    return _VIGN["v"]


def grana(t):
    rng = np.random.default_rng(int(t * FPS) + 5)
    n = rng.standard_normal((H // 2, W // 2)).astype(np.float32) * 5.5
    return cv2.resize(n, (W, H), interpolation=cv2.INTER_LINEAR)[..., None]


# neve: tre strati di fiocchi con velocità e dimensioni diverse
_NEVE = {}


def neve(t, intensita):
    if not _NEVE:
        rng = np.random.default_rng(3)
        for nome, n, rmin, rmax, vmin, vmax, a in (("lontana", 160, 1.0, 2.0, 55, 100, 0.55), ("media", 64, 2.2, 3.8, 130, 210, 0.75), ("vicina", 14, 8, 16, 320, 470, 0.30)):
            _NEVE[nome] = dict(x=rng.uniform(0, W, n), y=rng.uniform(0, H, n), r=rng.uniform(rmin, rmax, n), v=rng.uniform(vmin, vmax, n),
                               amp=rng.uniform(10, 46, n), w=rng.uniform(0.6, 1.8, n), ph=rng.uniform(0, 6.28, n), a=a)
    tot = np.zeros((H, W), np.float32)
    for nome, p in _NEVE.items():
        cv_ = np.zeros((H, W), np.uint8)
        xs = (p["x"] + p["amp"] * np.sin(p["w"] * t + p["ph"]) + 20 * t * (p["v"] / 300.0)) % W
        ys = (p["y"] + p["v"] * t) % H
        vis = (np.arange(len(xs)) < int(len(xs) * clamp(intensita)))
        for x, y, r, v_ in zip(xs[vis], ys[vis], p["r"][vis], vis[vis]):
            cv2.circle(cv_, (int(x), int(y)), max(int(round(r)), 1), 255, -1, cv2.LINE_AA)
        if nome == "vicina":
            cv_ = cv2.GaussianBlur(cv_, (0, 0), 7.0)
        elif nome == "media":
            cv_ = cv2.GaussianBlur(cv_, (0, 0), 1.3)
        tot += cv_.astype(np.float32) * p["a"]
    return tot[..., None] * np.array([0.96, 0.98, 1.0], np.float32)


def sprite_bokeh(r):
    if r not in _SPR:
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        d = np.sqrt(xx ** 2 + yy ** 2) / r
        disco = np.clip(1 - d, 0, 1) ** 0.5 * 0.55 + (np.clip(1 - np.abs(d - 0.92) * 9, 0, 1)) * 0.5
        disco *= (d <= 1)
        _SPR[r] = disco.astype(np.float32)
    return _SPR[r]


_BOK = {}


def bokeh(img_f, t, intensita):
    if not _BOK:
        rng = np.random.default_rng(21)
        n = 26
        _BOK.update(x=rng.uniform(0, W, n), y=rng.uniform(0, H, n), r=rng.integers(26, 108, n), vx=rng.uniform(-14, 14, n), vy=rng.uniform(-30, -8, n),
                    col=rng.choice(3, n), ph=rng.uniform(0, 6.28, n), w=rng.uniform(0.4, 1.1, n))
    colori = [(255, 196, 96), (255, 120, 80), (255, 232, 170)]
    for i in range(len(_BOK["x"])):
        r = int(_BOK["r"][i])
        sp = sprite_bokeh(r)
        x = int((_BOK["x"][i] + _BOK["vx"][i] * t) % (W + 2 * r) - r)
        y = int((_BOK["y"][i] + _BOK["vy"][i] * t) % (H + 2 * r) - r)
        a = intensita * (0.20 + 0.16 * math.sin(t * _BOK["w"][i] + _BOK["ph"][i]))
        if a <= 0.01:
            continue
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + 2 * r + 1, W), min(y + 2 * r + 1, H)
        if x1 <= x0 or y1 <= y0:
            continue
        s = sp[y0 - y:y1 - y, x0 - x:x1 - x, None]
        img_f[y0:y1, x0:x1] += s * np.array(colori[int(_BOK["col"][i])], np.float32) * a


_FASCI = {}


def fasci(t, intensita):
    if "f" not in _FASCI:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        luce = np.zeros((H, W), np.float32)
        for ox, ang, larg, forza in ((0.06, 0.34, 0.11, 0.9), (0.30, 0.13, 0.08, 0.7), (0.52, -0.02, 0.07, 1.0), (0.72, -0.14, 0.08, 0.7), (0.95, -0.34, 0.11, 0.9)):
            th = np.arctan2(xx - ox * W, yy + 1)
            luce += forza * np.exp(-(((th - ang) / larg) ** 2)) * np.clip(1 - yy / (H * 1.02), 0, 1) ** 0.85
        _FASCI["f"] = np.clip(luce, 0, 1.25)
    f = np.roll(_FASCI["f"], int(34 * math.sin(t * 0.55)), axis=1)
    return f[..., None] * np.array([230.0, 26.0, 14.0], np.float32) * 0.62 * intensita


# ------------------------------------------------------------------------------------------------ titoli e logo
_TXT = {}


def testo_rilievo(testo, size, larghezza=None, oro=True):
    """Scritta con spessore: strati scuri sfalsati dietro, faccia chiara con sfumatura dorata e alone caldo."""
    chiave = (testo, size, oro)
    if chiave in _TXT:
        return _TXT[chiave]
    f = font("Montserrat-ExtraBold.ttf", size)
    righe = testo.split("\n")
    dummy = ImageDraw.Draw(Image.new("L", (10, 10)))
    ws = [dummy.textlength(r, font=f) for r in righe]
    lh = int(size * 1.12)
    pad = int(size * 0.8)
    cw, chh = int(max(ws)) + pad * 2, lh * len(righe) + pad * 2
    mask = Image.new("L", (cw, chh), 0)
    d = ImageDraw.Draw(mask)
    for i, r in enumerate(righe):
        d.text((cw / 2, pad + lh * i + lh / 2), r, font=f, fill=255, anchor="mm")
    prof = max(int(size * 0.07), 6)
    out = Image.new("RGBA", (cw, chh), (0, 0, 0, 0))
    alone = mask.filter(ImageFilter.GaussianBlur(size * 0.18))
    out.paste(Image.new("RGBA", (cw, chh), (255, 120, 60, 130)), (0, 0), alone)
    for k in range(prof, 0, -1):
        c = int(40 + 110 * (1 - k / prof))
        out.paste(Image.new("RGBA", (cw, chh), (c, int(c * 0.12), int(c * 0.10), 255)), (int(k * 0.55), int(k * 0.9)), mask)
    grad = Image.new("RGBA", (cw, chh))
    gd = ImageDraw.Draw(grad)
    for y in range(chh):
        u = y / chh
        if oro:
            col = (int(255 - 15 * u), int(250 - 70 * u), int(235 - 150 * u))
        else:
            col = (255, 255, 255)
        gd.line([(0, y), (cw, y)], fill=col + (255,))
    out.paste(grad, (0, 0), mask)
    contorno = mask.filter(ImageFilter.MinFilter(3))
    bordo = Image.eval(ImageChops_sub(mask, contorno), lambda v: v)
    out.paste(Image.new("RGBA", (cw, chh), (255, 255, 255, 170)), (0, 0), bordo)
    arr = np.asarray(out).astype(np.float32)
    _TXT[chiave] = arr
    return arr


def ImageChops_sub(a, b):
    from PIL import ImageChops
    return ImageChops.subtract(a, b)


def incolla_rgba(img_f, rgba, cx, cy, scala=1.0, alpha=1.0, rot_y=0.0, rot=0.0):
    """Mette una scritta RGBA al centro (cx, cy) con scala, inclinazione nello spazio (rot_y) e rotazione."""
    if alpha <= 0.003 or scala <= 0.01:
        return
    h, w = rgba.shape[:2]
    pts = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = sx * w / 2 * scala, sy * h / 2 * scala
        k = 1.0 + 0.16 * math.sin(rot_y) * sx
        x2, y2 = x * math.cos(rot_y * 0.2), y * k
        xr = x2 * math.cos(rot) - y2 * math.sin(rot)
        yr = x2 * math.sin(rot) + y2 * math.cos(rot)
        pts.append((cx + xr, cy + yr))
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    Mx = cv2.getPerspectiveTransform(src, np.float32(pts))
    x0 = int(max(min(p[0] for p in pts) - 4, 0)); x1 = int(min(max(p[0] for p in pts) + 4, W))
    y0 = int(max(min(p[1] for p in pts) - 4, 0)); y1 = int(min(max(p[1] for p in pts) + 4, H))
    if x1 <= x0 or y1 <= y0:
        return
    T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float32)
    w_ = cv2.warpPerspective(rgba, T @ Mx, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = (w_[..., 3:4] / 255.0) * alpha
    img_f[y0:y1, x0:x1] = img_f[y0:y1, x0:x1] * (1 - a) + w_[..., :3] * a


_LOGO = {}


def logo_rgba(larghezza):
    if larghezza not in _LOGO:
        sys.path.insert(0, str(ROOT))
        from backend.make_logo_assets import load
        lock, _ = load()
        s = larghezza / lock.width
        im = lock.resize((larghezza, int(lock.height * s)), Image.LANCZOS)
        _LOGO[larghezza] = np.asarray(im).astype(np.float32)
    return _LOGO[larghezza]


def logo(img_f, t, cx, cy, larghezza, alpha, scala=1.0, shine=None, rot_y=0.0, reveal=1.0):
    """Logo con alone caldo e un riflesso di luce che lo attraversa; `reveal` lo scopre dall'alto verso il basso."""
    base = logo_rgba(larghezza).copy()
    h, w = base.shape[:2]
    if reveal < 1.0:
        yy = (np.arange(h, dtype=np.float32) / h)[:, None]
        base[..., 3] *= np.clip((reveal * 1.25 - yy) * 4, 0, 1)
    if shine is not None:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        s = (xx * 0.8 + yy * 0.6) / (w * 0.8 + h * 0.6)
        band = np.exp(-(((s - shine) / 0.07) ** 2))[..., None]
        base[..., :3] = np.clip(base[..., :3] + band * 90, 0, 255)
    pd = int(larghezza * 0.16)
    capa = np.zeros((h + 2 * pd, w + 2 * pd, 4), np.float32)
    capa[pd:pd + h, pd:pd + w] = base
    al = cv2.GaussianBlur(capa[..., 3], (0, 0), larghezza * 0.035)      # l'alone si calcola sul foglio con margine: niente bordi netti
    glow = np.zeros_like(capa)
    glow[..., 0], glow[..., 1], glow[..., 2], glow[..., 3] = 255, 120, 70, np.clip(al * 0.7, 0, 255)
    incolla_rgba(img_f, glow, cx, cy, scala * 1.0, alpha * 0.8, rot_y)
    incolla_rgba(img_f, capa, cx, cy, scala, alpha, rot_y)


_DID = {}


def didascalia(testo):
    if testo not in _DID:
        f = font("Inter-Bold.ttf", 50)
        d0 = ImageDraw.Draw(Image.new("L", (10, 10)))
        parole, righe, cur = testo.split(), [], ""
        for p in parole:
            prova = (cur + " " + p).strip()
            if d0.textlength(prova, font=f) > W * 0.82 and cur:
                righe.append(cur)
                cur = p
            else:
                cur = prova
        righe.append(cur)
        lh = 66
        im = Image.new("RGBA", (W, lh * len(righe) + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, r in enumerate(righe):
            d.text((W / 2 + 2, 24 + lh * i + 3), r, font=f, fill=(0, 0, 0, 200), anchor="mm")
            d.text((W / 2, 24 + lh * i), r, font=f, fill=(255, 255, 255, 255), anchor="mm")
        _DID[testo] = np.asarray(im.filter(ImageFilter.GaussianBlur(0.4))).astype(np.float32)
    return _DID[testo]


def scintille(img_f, t, scoppi):
    """Fuochi d'artificio dorati: ogni scoppio lancia scintille che salgono, rallentano e cadono."""
    cv_ = None
    for (tb, cx, cy, n, seme) in scoppi:
        tau = t - tb
        if tau < 0 or tau > 3.2:
            continue
        if cv_ is None:
            cv_ = np.zeros((H, W, 3), np.uint8)
        rng = np.random.default_rng(seme)
        ang = rng.uniform(0, 2 * math.pi, n)
        vel = rng.uniform(180, 520, n)
        for a, v in zip(ang, vel):
            d = v * (1 - math.exp(-tau * 2.2)) / 2.2
            x = cx + math.cos(a) * d
            y = cy + math.sin(a) * d + 120 * tau * tau
            al = math.exp(-tau / 1.1) * (0.55 + 0.45 * math.sin(tau * 22 + a * 7))
            if al < 0.03 or not (0 <= x < W and 0 <= y < H):
                continue
            r = 3 if tau < 0.4 else 2
            cv2.circle(cv_, (int(x), int(y)), r, (int(255 * al), int(226 * al), int(160 * al)), -1, cv2.LINE_AA)
    if cv_ is not None:
        img_f += cv_.astype(np.float32) + cv2.GaussianBlur(cv_, (0, 0), 6).astype(np.float32) * 1.6


SCOPPI = [(74.6, 270, 640, 70, 1), (76.7, 820, 520, 70, 2), (78.4, 540, 420, 90, 3), (80.2, 250, 760, 60, 4), (81.0, 850, 700, 60, 5)]

# ------------------------------------------------------------------------------------------------ fotogramma


def inten(t, punti):
    """Interpolazione lineare di un andamento (tempo, valore)."""
    if t <= punti[0][0]:
        return punti[0][1]
    for (a, va), (b, vb) in zip(punti, punti[1:]):
        if t <= b:
            return va + (vb - va) * (t - a) / (b - a)
    return punti[-1][1]


NEVE_I = [(0, 0.5), (6, 0.45), (36, 0.55), (54, 0.8), (66, 1.0), (90, 1.0)]
BOKEH_I = [(0, 0.2), (14, 0.35), (46, 0.7), (54, 1.0), (90, 1.3)]


def fotogramma(t):
    t = float(t)
    img = np.zeros((H, W, 3), np.float32)
    # 1) intro (0-6,6)
    if t < 6.9:
        img = intro(t)
    # 2) scene
    if t >= 5.4:
        base = None
        for sh, (a, b) in zip(SHOTS, FIN):
            if not (a <= t <= b):
                continue
            u = clamp((t - sh["s"]) / max(b - sh["s"], 0.01))
            rend = RENDER[sh["k"]](sh, u, t)
            rend = grading(rend, sh.get("look", "caldo"))
            if "buio" in sh:
                b0, b1 = sh["buio"]
                d = 1 - 0.62 * smooth((t - b0) / 3.0) if t < b1 else 0.38
                rend = (rend.astype(np.float32) * d).astype(np.uint8)
            al = smooth((t - sh["s"]) / sh["f"])
            if base is None:
                base = rend.astype(np.float32) if al >= 0.999 else img * (1 - al) + rend.astype(np.float32) * al
            else:
                base = base * (1 - al) + rend.astype(np.float32) * al
        if base is not None:
            img = base
    # 3) atmosfera: bagliore, neve, luci
    img += bagliore(np.clip(img, 0, 255), 0.55)
    ni = inten(t, NEVE_I)
    img += neve(t, ni) * (0.9 if t < 66 else 1.0)
    bk = inten(t, BOKEH_I)
    bokeh(img, t, bk * (0.4 if t < 6 else 1.0))
    # 4) testi, finale
    if t >= 66.0:
        finale(img, t)
    # 5) didascalie
    for testo, a, b in TD:
        if a <= t <= b and not (t >= 66.0 and testo.startswith("Da Pasquale")):
            al = smooth((t - a) / 0.22) * smooth((b - t) / 0.22)
            d = didascalia(testo)
            incolla_rgba(img, d, W / 2, 1585, 1.0, al * 0.98)
    # 6) taglio finale colore, vignetta, grana
    img = img * vignetta() + grana(t)
    # dissolvenza finale
    img *= smooth((DUR - t) / 1.4) if t > DUR - 1.4 else 1.0
    if t < 0.7:
        img *= smooth(t / 0.7)
    return np.clip(img, 0, 255).astype(np.uint8)


def intro(t):
    img = np.zeros((H, W, 3), np.float32)
    img += fasci(t, smooth(t / 3.0) * (1 - 0.5 * smooth((t - 4.8) / 1.5)))
    img += (np.linspace(0, 1, H, dtype=np.float32)[:, None, None] ** 3) * np.array([60, 6, 4], np.float32) * smooth(t / 2.0)
    # logo
    if t > 0.9:
        u = (t - 0.9) / 3.2
        al = smooth((t - 0.9) / 1.0)
        sc = 0.9 + 0.12 * ease_out(u) + (0.0 if t < 5.0 else 0.06 * smooth((t - 5.0) / 1.0))
        shine = -0.2 + 1.5 * clamp((t - 2.0) / 2.4)
        logo(img, t, W / 2, H * 0.43, 760, al * (1 - smooth((t - 5.5) / 0.9)), sc, shine=shine, rot_y=0.10 * math.sin(t * 0.9), reveal=clamp((t - 0.9) / 1.6) if t < 2.5 else 1.0)
    # data
    if 3.3 < t < 6.5:
        f = testo_rilievo("NATALE 2026", 76)
        al = smooth((t - 3.3) / 0.9) * (1 - smooth((t - 5.7) / 0.8))
        incolla_rgba(img, f, W / 2, H * 0.67, 0.88 + 0.08 * ease_out((t - 3.3) / 1.5), al, 0.1 * math.sin(t))
    return img


_TILE = {}
CONTATTI = None


def contatti():
    """Indirizzi reali del sito (contenuti/testi.json), così i QR puntano sempre ai profili giusti."""
    global CONTATTI
    if CONTATTI is None:
        import json
        d = json.loads((ROOT / "contenuti" / "testi.json").read_text(encoding="utf-8"))
        CONTATTI = dict(instagram=d["instagram"], facebook=d["facebook"], tiktok=d["tiktok"], telefono=d["telefono"], email=d["email"], zona=d["zone"],
                        orari=d["orari"], app="https://lmcservice.duckdns.org/")
    return CONTATTI


def handle(url):
    return "@" + url.rstrip("/").split("/")[-1].lstrip("@")


def tile_qr(chiave):
    """Cartolina con QR code, nome della piattaforma e indirizzo breve."""
    if chiave in _TILE:
        return _TILE[chiave]
    sys.path.insert(0, str(ROOT))
    from backend.kit_qr import qr_image
    c = contatti()
    voci = {
        "instagram": ("Instagram", handle(c["instagram"]), c["instagram"], (225, 48, 108)),
        "facebook": ("Facebook", "La Music Company Service", c["facebook"], (24, 119, 242)),
        "tiktok": ("TikTok", handle(c["tiktok"]), c["tiktok"], (254, 44, 85)),
        "app": ("Scarica l'app", "Apri e tocca «Installa»", c["app"], (225, 29, 20)),
    }
    nome, sotto, url, col = voci[chiave]
    TW, TH, QS = 405, 462, 322
    im = Image.new("RGBA", (TW + 60, TH + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ombra = Image.new("L", im.size, 0)
    ImageDraw.Draw(ombra).rounded_rectangle((30, 40, 30 + TW, 40 + TH), 34, fill=150)
    im.paste(Image.new("RGBA", im.size, (0, 0, 0, 255)), (0, 0), ombra.filter(ImageFilter.GaussianBlur(14)))
    d.rounded_rectangle((30, 30, 30 + TW, 30 + TH), 34, fill=(247, 247, 249, 255))
    d.rounded_rectangle((30, 30, 30 + TW, 30 + 16), 8, fill=col + (255,))
    d.rectangle((30, 30 + 8, 30 + TW, 30 + 16), fill=col + (255,))
    qr = qr_image(url, box=10, border=1).resize((QS, QS), Image.NEAREST)
    im.paste(qr, (30 + (TW - QS) // 2, 30 + 34))
    d.text((30 + TW / 2, 30 + 34 + QS + 38), nome, font=font("Montserrat-ExtraBold.ttf", 33), fill=(22, 22, 28, 255), anchor="mm")
    d.text((30 + TW / 2, 30 + 34 + QS + 76), sotto, font=font("Inter-Bold.ttf", 25), fill=(90, 90, 100, 255), anchor="mm")
    _TILE[chiave] = np.asarray(im).astype(np.float32)
    return _TILE[chiave]


T_FIN = 81.0                                         # inizio della pagina finale con i QR


def pagina_finale(img, t):
    u = t - T_FIN
    # logo in alto, più piccolo
    al = smooth(u / 0.9)
    logo(img, t, W / 2, 335, 520, al, 1.0, shine=-0.2 + 1.5 * clamp((t - T_FIN - 0.4) / 2.2), rot_y=0.05 * math.sin(t * 0.9))
    f = font("Inter-Bold.ttf", 44)
    riga = Image.new("RGBA", (W, 90), (0, 0, 0, 0))
    ImageDraw.Draw(riga).text((W / 2, 40), "Inquadra e seguici", font=f, fill=(255, 255, 255, 240), anchor="mm")
    incolla_rgba(img, np.asarray(riga).astype(np.float32), W / 2, 520, 1.0, smooth((u - 0.5) / 0.7))
    pos = {"instagram": (W / 2 - 215, 770), "facebook": (W / 2 + 215, 770), "tiktok": (W / 2 - 215, 1255), "app": (W / 2 + 215, 1255)}
    for k, chiave in enumerate(("instagram", "facebook", "tiktok", "app")):
        t0 = 0.9 + 0.35 * k
        a = smooth((u - t0) / 0.6)
        if a <= 0:
            continue
        cx, cy = pos[chiave]
        incolla_rgba(img, tile_qr(chiave), cx, cy, 0.82 + 0.18 * ease_out((u - t0) / 0.8), a, 0.0)
    c = contatti()
    info = Image.new("RGBA", (W, 150), (0, 0, 0, 0))
    d = ImageDraw.Draw(info)
    d.text((W / 2, 36), f"{c['telefono']}  ·  {c['orari']}", font=font("Inter-Bold.ttf", 38), fill=(255, 255, 255, 245), anchor="mm")
    d.text((W / 2, 92), f"{c['email']}  ·  {c['zona']}", font=font("Inter-Bold.ttf", 30), fill=(255, 170, 140, 255), anchor="mm")
    incolla_rgba(img, np.asarray(info).astype(np.float32), W / 2, 1548, 1.0, smooth((u - 2.4) / 0.9))


def finale(img, t):
    if 68.8 <= t < 77.8:
        u = t - 68.8
        al = smooth(u / 0.8) * (1 - smooth((t - 76.4) / 1.2))
        sc = 1.32 - 0.32 * ease_out(u / 1.2) + 0.015 * math.sin(t * 1.4)
        f = testo_rilievo("Buon\nNatale", 200)
        incolla_rgba(img, f, W / 2, H * 0.40, sc, al, 0.30 * math.sin(t * 0.9) * math.exp(-u / 4.5), 0.0)
    if 72.9 <= t < 77.8:
        u = t - 72.9
        al = smooth(u / 0.8) * (1 - smooth((t - 76.4) / 1.2))
        f = testo_rilievo("e felice anno nuovo", 74)
        incolla_rgba(img, f, W / 2, H * 0.62, 0.92 + 0.08 * ease_out(u / 1.4), al, 0.05 * math.sin(t))
    if 77.4 <= t < 81.9:
        u = t - 77.4
        al = smooth(u / 0.8) * (1 - smooth((t - 80.4) / 0.9))
        f = testo_rilievo("2027", 230)
        incolla_rgba(img, f, W / 2, H * 0.40, 1.15 - 0.15 * ease_out(u / 1.3), al, 0.22 * math.sin(t * 0.8))
        f2 = testo_rilievo("Pasquale Toppi\ne tutto il team", 62, oro=False)
        incolla_rgba(img, f2, W / 2, H * 0.64, 0.95, smooth((u - 0.6) / 0.8) * (1 - smooth((t - 80.4) / 0.9)), 0.0)
    if t >= T_FIN:
        pagina_finale(img, t)
    scintille(img, t, SCOPPI)


# ------------------------------------------------------------------------------------------------ audio


def mixa_audio(uscita_wav, musica):
    """Voce + musica: il volume della musica si abbassa quando parla la voce; entrata e uscita morbide; tetto sui picchi."""
    import wave
    voce = tempfile.mktemp(suffix=".wav")
    mus_w = tempfile.mktemp(suffix=".wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(AQUI / "assets" / "narrazione.mp3"), "-ar", "44100", "-ac", "1", voce], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(musica), "-ar", "44100", "-ac", "2", mus_w], check=True)
    with wave.open(voce) as w:
        v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    with wave.open(mus_w) as w:
        m = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, 2) / 32768
    sr = 44100
    n = int(DUR * sr)
    voc = np.zeros(n, np.float32)
    i0 = int(OFFSET_VOCE * sr)
    voc[i0:i0 + len(v)] = v[: n - i0]
    mus = np.zeros((n, 2), np.float32)
    mus[: min(n, len(m))] = m[:n]
    t = np.arange(n) / sr
    mus *= np.minimum(t / 1.2, 1)[:, None] * np.minimum((DUR - t) / 4.0, 1)[:, None]

    def media(x, k):
        c = np.cumsum(np.insert(x, 0, 0.0))
        y = (c[k:] - c[:-k]) / k
        return np.pad(y, (k // 2, len(x) - len(y) - k // 2), mode="edge")

    env = media(np.abs(voc), int(0.35 * sr))
    env = np.clip(env / 0.10, 0, 1)
    env = media(env, int(0.9 * sr))
    gain = 1.0 - 0.52 * np.clip(env * 1.4, 0, 1)
    mix = mus * gain[:, None] * 1.0 + np.stack([voc, voc], 1) * 1.2
    mix = np.tanh(mix * 1.05) / np.tanh(1.05) * 0.93
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(uscita_wav, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ------------------------------------------------------------------------------------------------ rendering a blocchi


def lavora(args):
    a, b, out = args
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
           "-crf", "14", "-pix_fmt", "yuv420p", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(a, b):
        p.stdin.write(fotogramma(i / FPS).tobytes())
    p.stdin.close()
    p.wait()
    return out


def video(uscita):
    uscita = Path(uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="natale_"))
    blocchi = []
    passo = 135
    for a in range(0, NFR, passo):
        blocchi.append((a, min(a + passo, NFR), str(tmp / f"b{a:05d}.mp4")))
    with Pool(4) as pool:
        for k, r in enumerate(pool.imap(lavora, blocchi)):
            print(f"blocco {k + 1}/{len(blocchi)}", flush=True)
    lst = tmp / "l.txt"
    lst.write_text("\n".join(f"file '{b[2]}'" for b in blocchi))
    senza = tmp / "senza_audio.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-maxrate", "6M", "-bufsize", "12M",
                    "-pix_fmt", "yuv420p", "-profile:v", "high", "-an", "-t", str(DUR), str(senza)], check=True)
    versioni = [("B", AQUI / "assets" / "musica_B.mp3", uscita), ("A", AQUI / "assets" / "musica_A.mp3", uscita.with_name(uscita.stem + "_musica_alternativa.mp4"))]
    for nome, mus, dest in versioni:
        wav = tmp / f"mix_{nome}.wav"
        mixa_audio(str(wav), mus)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(senza), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", "-t", str(DUR), str(dest)], check=True)
        print("fatto:", dest, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "anteprima":
        d = AQUI / "anteprime"
        d.mkdir(exist_ok=True)
        for s in sys.argv[2:]:
            Image.fromarray(fotogramma(float(s))).save(d / f"t{float(s):06.2f}.jpg", quality=90)
            print("anteprima", s)
    elif sys.argv[1] == "video":
        video(sys.argv[2])
