#!/usr/bin/env python3
"""Mini-histoire à choix (3 options) : scène illustrée + narration + vote. Voix Piper SIWIS (CC BY 4.0)."""
import math, os, sys, json, wave, subprocess, textwrap, random
import numpy as np
from PIL import Image, ImageDraw
from moteur2d import *

def ascenseur(im, d, t, p, cfg):
    """p = progression 0..1 de la scène ; étage affiché selon cfg."""
    cx, cy = 540, 860
    d.rounded_rectangle((cx-380, cy-470, cx+380, cy+420), 30, fill=(70, 70, 90), outline=(20, 12, 40), width=10)
    # écran d'étage
    etage = cfg["etage"](p)
    d.rounded_rectangle((cx-170, cy-440, cx+170, cy-330), 20, fill=(15, 10, 20), outline=(200, 200, 210), width=6)
    d.text((cx, cy-385), etage, font=font(84), anchor="mm", fill=(255, 60, 60) if int(t*4) % 2 or cfg.get("fixe") else (120, 20, 20))
    # portes
    ouv = ease((p-cfg.get("ouvre", 2))/0.15) if p > cfg.get("ouvre", 2) else 0
    ow = int(330*ouv)
    d.rectangle((cx-330, cy-300, cx+330, cy+400), fill=cfg["derriere"] if ouv > 0 else (30, 25, 40))
    if ouv > 0 and cfg.get("lueur"):
        for r in range(5): d.rectangle((cx-300+r*45, cy-270+r*60, cx+300-r*45, cy+380-r*40), fill=cfg["lueur"]+(70,))
    d.rectangle((cx-330, cy-300, cx-ow, cy+400), fill=(150, 155, 170), outline=(20, 12, 40), width=7)
    d.rectangle((cx+ow, cy-300, cx+330, cy+400), fill=(135, 140, 155), outline=(20, 12, 40), width=7)
    # secousse
    return

def faire_histoire(cfg, sortie):
    lgn = cfg["lignes"]    # (clé, parlé, vitesse, sous-titre)
    sons = {k: voix(tx, v) for k, tx, v, st in lgn}
    t0 = 0.25; deb = {}; fin = {}
    for k, tx, v, st in lgn:
        deb[k] = t0; fin[k] = t0+len(sons[k])/SR; t0 = fin[k]+.2
    total = t0+.4
    n = int((total+1)*SR); mix = np.zeros(n, np.float32)
    for k in sons: i = int(deb[k]*SR); mix[i:i+len(sons[k])] += sons[k]*.9
    # tension : ronronnement + bips qui montent pendant la montée
    ts = np.arange(n)/SR
    mont = (ts > deb["s2"]) & (ts < fin["s2"]+.2)
    mix += (np.sin(2*np.pi*(80+30*ts)*ts)*.05*mont).astype(np.float32)
    for k, f in (("s3", 1320), ("choix", 880)):
        i = int(fin[k]*SR) if k == "s3" else int(deb[k]*SR); b = bip(f, .5, .5); mix[i:i+len(b)] += b[:max(0, n-i)]
    notes = [196, 233, 196, 262]
    for i in range(int(total*2)):
        s0 = int(i*SR*.5); b = bip(notes[i % 4], .45, .06); mix[s0:s0+len(b)] += b[:max(0, min(len(b), n-s0))]
    mix = np.clip(mix, -1, 1)
    wav = os.path.join(HERE, "_audio_h.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(total*SR)]*32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", sortie], stdin=subprocess.PIPE)
    cols = [(235, 70, 110), (40, 150, 240), (60, 190, 110)]
    for f in range(int(total*FPS)):
        t = f/FPS; im = fond(cfg["theme"], t); d = ImageDraw.Draw(im, "RGBA")
        texte(d, (W/2, 130), "HISTOIRE À CHOIX", 54, (255, 255, 255), 8)
        texte(d, (W/2, 250), cfg["titre"], 104, (255, 235, 60), 12)
        cur = next((k for k, *_ in reversed(lgn) if t >= deb[k]), lgn[0][0])
        if t < deb["choix"]:
            p = (t-deb["s1"])/(deb["choix"]-deb["s1"])*3          # 0..3 : s1, s2, s3...
            sc = {"s1": 0, "s2": 1, "s3": 2}.get(cur, 2)
            local = clamp((t-deb[cur])/(fin[cur]-deb[cur]+.3)) if cur in deb else 0
            pp = sc+local
            dx = 8*math.sin(t*40) if cur == "s2" else 0
            tmp = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(tmp)
            ascenseur(tmp, dd, t, pp, cfg); im.paste(tmp, (int(dx), 0), tmp); d = ImageDraw.Draw(im, "RGBA")
        else:
            e0 = deb["choix"]
            for num in (1, 2, 3):
                k = ease((t-e0-.25*num)/.35)
                x = W/2+(1 if num % 2 else -1)*(1-k)*900
                act = deb.get("o%d" % num) is not None and deb["o%d" % num] <= t < fin["o%d" % num]+.1
                carte(im, x, 560+num*320-330, 900, 270, cols[num-1], num, cfg["options"][num-1], 1+.05*math.sin(t*14) if act else 1.0, act)
            d = ImageDraw.Draw(im, "RGBA")
        if t >= deb["vote"] and t < deb["suite"]:
            d.rounded_rectangle((120, 1380, 960, 1510), 40, fill=(255, 255, 255, 240), outline=(20, 12, 40), width=7)
            d.text((540, 1445), "Écris 1, 2 ou 3 !", font=font(72), anchor="mm", fill=(20, 12, 40))
        hum = "wow" if cur in ("s2", "s3", "choix") else "normal"
        perso(d, 190, 1630, t, hum, .8)
        sub = next((st for k, tx, v, st in lgn if k == cur), "")
        if sub: texte(d, (W/2+90, 1800), "\n".join(textwrap.wrap(sub, 30)), 46, (255, 255, 255), 8, spacing=4)
        d.rectangle((0, 0, W*t/total, 14), fill=(255, 235, 60))
        ff.stdin.write(im.convert("RGB").tobytes())
    ff.stdin.close(); ff.wait(); print("durée", round(total, 1), "OK")

if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1]))
    cfg["etage"] = lambda p: "0" if p < 1 else str(min(99, int((p-1)*99))) if p < 2 else "-1"
    cfg["derriere"] = (255, 210, 90); cfg["lueur"] = (255, 240, 160); cfg["ouvre"] = 2.3
    faire_histoire(cfg, sys.argv[2])
