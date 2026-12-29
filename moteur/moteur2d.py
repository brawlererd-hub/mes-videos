#!/usr/bin/env python3
"""Moteur 2D simple : vidéo verticale « tu préfères / écris 1 ou 2 », voix Piper (SIWIS, CC BY 4.0)."""
import math, random, subprocess, wave, os, sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from piper import PiperVoice

W, H, FPS, SR = 1080, 1920, 30, 44100
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf"
_voice = None
_fonts = {}

def font(n):
    if n not in _fonts: _fonts[n] = ImageFont.truetype(FONT, n)
    return _fonts[n]

def voix(texte, vitesse=1.0):
    """Synthèse -> tableau float32 à 44100 Hz."""
    global _voice
    if _voice is None:
        _voice = PiperVoice.load(os.path.join(HERE, "vits-piper-fr_FR-siwis-medium/fr_FR-siwis-medium.onnx"))
    tmp = os.path.join(HERE, "_t.wav")
    from piper import SynthesisConfig
    with wave.open(tmp, "wb") as w:
        _voice.synthesize_wav(texte, w, syn_config=SynthesisConfig(length_scale=1.0/vitesse))
    with wave.open(tmp, "rb") as w:
        sr = w.getframerate(); y = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)/32768
    n = int(len(y)*SR/sr)
    return np.interp(np.linspace(0, len(y)-1, n), np.arange(len(y)), y).astype(np.float32)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return x*x*(3-2*x)
def pop(x):  # rebond à l'apparition
    x = clamp(x); return 1+0.18*math.sin(x*math.pi)*(1-x)*2 if x < 1 else 1.0

THEMES = {
    "neon":   ((30, 10, 90), (200, 40, 190), (0, 230, 230)),
    "feu":    ((120, 20, 10), (255, 140, 20), (255, 230, 90)),
    "ocean":  ((5, 40, 110), (20, 170, 220), (140, 255, 230)),
    "jungle": ((10, 70, 40), (110, 200, 70), (255, 235, 120)),
    "bonbon": ((150, 40, 170), (255, 130, 190), (255, 240, 160)),
    "neige":  ((40, 70, 150), (170, 210, 255), (255, 255, 255)),
}

def fond(theme, t):
    c1, c2, c3 = THEMES[theme]
    ys = np.linspace(0, 1, H)[:, None] + 0.15*math.sin(t*0.8)
    ys = np.clip(ys, 0, 1)
    a = np.array(c1)[None, None, :]; b = np.array(c2)[None, None, :]
    img = (a*(1-ys[:, :, None]) + b*ys[:, :, None]) * np.ones((1, W, 1))
    im = Image.fromarray(img.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    g = random.Random(5)
    for i in range(14):
        x = g.uniform(0, W); r = g.uniform(40, 140); v = g.uniform(.3, 1)
        y = (g.uniform(0, H) - t*60*v) % (H+300) - 150
        d.ellipse((x-r, y-r, x+r, y+r), fill=c3+(34,))
    return im

def texte(d, xy, s, taille, fill=(255, 255, 255), contour=10, ancre="mm", spacing=8):
    d.multiline_text(xy, s, font=font(taille), anchor=ancre, fill=fill, stroke_width=contour,
                     stroke_fill=(20, 12, 40), align="center", spacing=spacing)

def carte(im, cx, cy, w, h, couleur, num, label, echelle=1.0, actif=False, fade=1.0):
    w2, h2 = int(w*echelle), int(h*echelle)
    c = Image.new("RGBA", (w2+40, h2+40), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
    d.rounded_rectangle((20, 20, w2+20, h2+20), 60, fill=couleur+(int(255*fade),),
                        outline=(255, 235, 60, 255) if actif else (255, 255, 255, int(255*fade)), width=14 if actif else 8)
    d.ellipse((50, 50, 50+150*echelle, 50+150*echelle), fill=(255, 255, 255, int(255*fade)))
    d.text((50+75*echelle, 50+75*echelle), str(num), font=font(int(110*echelle)), anchor="mm", fill=couleur+(255,))
    lines = label.split("\n"); size = int(86*echelle) if max(map(len, lines)) < 13 else int(66*echelle)
    d.multiline_text((20+w2*0.56, 20+h2*0.55), label, font=font(size), anchor="mm", fill=(255, 255, 255, int(255*fade)),
                     stroke_width=7, stroke_fill=(20, 12, 40, int(255*fade)), align="center", spacing=8)
    im.paste(c, (int(cx-w2/2-20), int(cy-h2/2-20)), c)

def perso(d, cx, cy, t, humeur="normal", s=1.0):
    """Petit personnage en blocs qui rebondit."""
    b = abs(math.sin(t*5))*22*s
    y = cy-b
    d.rounded_rectangle((cx-70*s, y-120*s, cx+70*s, y+60*s), 18, fill=(255, 190, 60), outline=(20, 12, 40), width=7)      # corps
    d.rounded_rectangle((cx-90*s, y-310*s, cx+90*s, y-130*s), 22, fill=(255, 215, 150), outline=(20, 12, 40), width=7)   # tête
    ox = 6*math.sin(t*2)
    for ex in (-40, 40):
        d.rectangle((cx+ex*s-14*s+ox, y-250*s, cx+ex*s+14*s+ox, y-205*s), fill=(20, 12, 40))
    if humeur == "wow": d.ellipse((cx-22*s, y-190*s, cx+22*s, y-150*s), fill=(20, 12, 40))
    else: d.rectangle((cx-40*s, y-180*s, cx+40*s, y-165*s), fill=(20, 12, 40))
    ba = math.sin(t*6)*25*s if humeur == "wow" else 0
    d.rounded_rectangle((cx-130*s, y-100*s-ba, cx-70*s, y+10*s), 14, fill=(255, 215, 150), outline=(20, 12, 40), width=6)
    d.rounded_rectangle((cx+70*s, y-100*s+ba, cx+130*s, y+10*s), 14, fill=(255, 215, 150), outline=(20, 12, 40), width=6)
    d.rectangle((cx-55*s, y+60*s, cx-8*s, y+150*s), fill=(60, 80, 200)); d.rectangle((cx+8*s, y+60*s, cx+55*s, y+150*s), fill=(60, 80, 200))

def confettis(d, t0, t, theme):
    g = random.Random(11); cols = [(255, 235, 60), (255, 90, 120), (80, 230, 255), (120, 255, 140)]
    for i in range(60):
        x = g.uniform(0, W); v = g.uniform(500, 1100); ph = g.uniform(0, 2)
        y = -100 + (t-t0-ph*0.2)*v
        if 0 < y < H+100 and t > t0:
            r = g.uniform(10, 22); col = cols[i % 4]; a = (t*6+i) % 6.28
            d.polygon([(x+r*math.cos(a), y+r*math.sin(a)), (x+r*math.cos(a+2), y+r*math.sin(a+2)),
                       (x+r*math.cos(a+4), y+r*math.sin(a+4))], fill=col)

def bip(f, dur, vol=.5):
    t = np.arange(int(SR*dur))/SR
    return (np.sin(2*np.pi*f*t)*np.exp(-t*7)*vol).astype(np.float32)

def faire(cfg, sortie):
    """cfg : dict(theme, A, B, gagnant(1|2), reaction, suite, hook, accroche_vue)."""
    A, B, gag = cfg["A"], cfg["B"], cfg["gagnant"]
    lgn = [  # (clé, parlé, vitesse)
        ("hook",   cfg["hook"], 1.08),
        ("c1",     "Numéro un : " + cfg["parle_A"], 1.05),
        ("c2",     "Numéro deux : " + cfg["parle_B"], 1.05),
        ("vote",   "Écris ton numéro en commentaire !", 1.08),
        ("cd",     "Trois. Deux. Un.", .85),
        ("res",    cfg["resultat"], 1.05),
        ("reac",   cfg["reaction"], 1.05),
        ("suite",  cfg["suite"], 1.08),
    ]
    cache = os.path.join(HERE, "_voix_" + os.path.basename(sortie) + ".json")
    sons = {k: voix(tx, v) for k, tx, v in lgn}
    t = 0.2; deb = {}; fin = {}
    for k, tx, v in lgn:
        deb[k] = t; fin[k] = t+len(sons[k])/SR; t = fin[k]+(0.15 if k != "cd" else 0.1)
    total = t+0.5
    # audio
    n = int(total*SR)+SR; mix = np.zeros(n, np.float32)
    for k in sons: i = int(deb[k]*SR); mix[i:i+len(sons[k])] += sons[k]*.9
    for k, f in (("c1", 700), ("c2", 900), ("res", 1100)):
        i = int(deb[k]*SR); b = bip(f, .25); mix[i:i+len(b)] += b
    for j, f in enumerate((500, 500, 800)):   # compte à rebours
        i = int((deb["cd"]+j*0.55)*SR); b = bip(f, .3); mix[i:i+len(b)] += b
    # petite musique de fond (arpège)
    notes = [262, 330, 392, 330]; bas = np.zeros_like(mix)
    for i in range(int(total*4)):
        s0 = int(i*SR*.25); b = bip(notes[i % 4]*(1 if (i//16) % 2 == 0 else 1.125), .22, .07); bas[s0:s0+len(b)] += b[:max(0, min(len(b), n-s0))]
    mix += bas
    mix = np.clip(mix, -1, 1)
    wav = os.path.join(HERE, "_audio.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(total*SR)]*32767).astype(np.int16).tobytes())
    # images
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", sortie],
                          stdin=subprocess.PIPE)
    cols = {1: (235, 70, 110), 2: (40, 150, 240)}
    nf = int(total*FPS); th = cfg["theme"]
    for f in range(nf):
        t = f/FPS; im = fond(th, t); d = ImageDraw.Draw(im, "RGBA")
        # question
        k = ease((t-deb["hook"]+.05)/.25)
        texte(d, (W/2, 250), cfg["titre"], int(112*(0.6+0.4*k)*pop((t-deb["hook"])/.5)), (255, 235, 60), 12)
        # cartes
        resu = t >= deb["res"]
        a1 = deb["c1"] <= t < fin["c1"]+.15; a2 = deb["c2"] <= t < fin["c2"]+.15
        for num, cy, vis, act, label in ((1, 700, deb["hook"]+.5, a1, A), (2, 1080, deb["hook"]+1.0, a2, B)):
            e = ease((t-vis)/.35); x = W/2+(-1 if num == 1 else 1)*(1-e)*900
            ech = 1.0; fade = 1.0
            if act: ech = 1+.06*math.sin((t-(deb["c1"] if num == 1 else deb["c2"]))*14)
            if resu:
                if num == gag: ech = 1.08+.03*math.sin(t*8)
                else: fade = max(.25, 1-(t-deb["res"])*2)
            carte(im, x, cy, 900, 330, cols[num], num, label, ech, act or (resu and num == gag), fade)
        d = ImageDraw.Draw(im, "RGBA")
        # personnage
        hum = "wow" if (a1 or a2 or resu) else "normal"
        perso(d, 250, 1590, t, hum, .95)
        # bulles de texte à droite du perso
        msg = None
        if t < deb["c1"]: msg = "Écris 1 ou 2 !"
        if deb["vote"] <= t < deb["cd"]: msg = "1 ou 2 ?"
        if deb["cd"] <= t < fin["cd"]+.2:
            idx = min(2, int((t-deb["cd"])/.55)); msg = str(3-idx)
            texte(d, (W/2, 960), msg, int(420*pop(((t-deb["cd"])%.55)/.4)), (255, 255, 255), 22); msg = None
        if resu and t < deb["suite"]: msg = cfg["bulle_res"]
        if t >= deb["suite"]: msg = "Abonne-toi !"
        if msg:
            d.rounded_rectangle((420, 1520, 1040, 1700), 40, fill=(255, 255, 255, 235), outline=(20, 12, 40), width=7)
            d.text((730, 1610), msg, font=font(64 if len(msg) < 12 else 52), anchor="mm", fill=(20, 12, 40))
        if resu: confettis(d, deb["res"], t, th)
        # sous-titre
        cur = next((k for k, *_ in reversed(lgn) if t >= deb[k]), None)
        sub = {"hook": cfg["hook"], "c1": "1 : " + cfg["parle_A"], "c2": "2 : " + cfg["parle_B"], "vote": "Écris ton numéro en commentaire !", "res": cfg["resultat"], "reac": cfg["reaction"], "suite": cfg["suite"]}.get(cur)
        if sub:
            texte(d, (W/2, 1820), "\n".join(__import__("textwrap").wrap(sub, 32)), 46, (255, 255, 255), 8, spacing=4)
        # barre de progression
        d.rectangle((0, 0, W*t/total, 14), fill=(255, 235, 60))
        ff.stdin.write(im.convert("RGB").tobytes())
    ff.stdin.close(); ff.wait()
    print("durée", round(total, 1), "OK")

if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1])); faire(cfg, sys.argv[2])
