"""Descrizione social, sottotitoli (.srt) e README della cartella Natale. Uso: python natale/crea_testi.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render

OUT = Path(__file__).resolve().parent / "uscita"
OUT.mkdir(exist_ok=True)


def ts(x):
    h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s % 1) * 1000)):03d}"


# sottotitoli: un blocco per riga di didascalia (l'ultima, «Buon Natale e felice anno nuovo», è nel titolo a schermo)
righe = [(t, a, b) for t, a, b in render.TD]
righe.append(("Buon Natale, e un felice anno nuovo.", 68.2, 72.2))
srt = []
for i, (t, a, b) in enumerate(righe, 1):
    srt.append(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n")
(OUT / "Natale_LMC_2026_sottotitoli.srt").write_text("\n".join(srt), encoding="utf-8")

handle = render.handle(render.contatti()["instagram"])
(OUT / "Natale_LMC_2026_descrizione_social.txt").write_text("""DESCRIZIONE PER INSTAGRAM / FACEBOOK / TIKTOK  (copia e incolla)
==================================================================

✨ C'è una magia che nasce prima della musica. ✨

Dietro ogni evento ci sono notti lunghe, cavi, riflettori, casse da portare in spalla e sguardi che non hanno bisogno di parole.
Questo Natale vogliamo dire grazie a chi ci ha scelti, a chi ci ha creduto e a chi ci ha fatto sentire parte della sua festa.

🎄 Da Pasquale Toppi e da tutto il team di La Music Company Service:
BUON NATALE e un FELICE ANNO NUOVO! 🎆

📍 Napoli · Audio · Video · Luci
📩 Scrivici per il tuo prossimo evento nel 2027.

#LaMusicCompanyService #LMCService #BuonNatale #FeliceAnnoNuovo #Natale2026 #Napoli #AudioVideoLuci #EventiNapoli #ServiceAudioLuci #DietroLeQuinte #TeamLMC #Auguri #Eventi #Palco #Luci


VERSIONE BREVE (TikTok / Reel, massimo 150 caratteri)
-----------------------------------------------------
Da Pasquale e dal team LMC Service: Buon Natale e felice anno nuovo! 🎄✨ #BuonNatale #LMCService #Napoli


TESTO PER LA STORIA / PRIMO COMMENTO
------------------------------------
Grazie a chi ci ha scelti nel 2026. Ci vediamo sotto i riflettori! 🎇


NOTE PER LA PUBBLICAZIONE
-------------------------
- Formato verticale 9:16 (1080x1920), 90 secondi: adatto a Reel Instagram, TikTok, Storie e Shorts. Su Facebook e Instagram il Reel può durare fino a 90 secondi.
- Il video ha già i sottotitoli incisi. Il file .srt serve solo se la piattaforma li chiede a parte.
- Orario consigliato: 23 o 24 dicembre, tra le 18 e le 21; oppure il giorno di Natale al mattino.
- Se vuoi, tagga {handle}.
""".replace("{handle}", handle), encoding="utf-8")
print("testi scritti in", OUT)
