#!/usr/bin/env python3
"""Devinette à 3 réponses : question, compte à rebours, réponse. Voix Piper SIWIS (CC BY 4.0)."""
import math, os, sys, json, wave, subprocess, textwrap
import numpy as np
from PIL import Image, ImageDraw
from moteur2d import *

def faire_devinette(cfg, sortie):
    rep = cfg["bonne"]
    lgn = [("q", cfg["question"], 1.05), ("o1", "Numéro un : " + cfg["parle"][0], 1.05), ("o2", "Numéro deux : " + cfg["parle"][1], 1.05),
           ("o3", "Numéro trois : " + cfg["parle"][2], 1.05), ("vote", "Écris ton numéro en commentaire !", 1.08),
           ("cd", "Trois. Deux. Un.", .85), ("rep", cfg["reponse"], 1.05), ("fait", cfg["fait"], 1.05), ("suite", "Abonne-toi pour la prochaine devinette !", 1.08)]
    sons = {k: voix(tx, v) for k, tx, v in lgn}
    t0 = .25; deb = {}; fin = {}
    for k, tx, v in lgn: deb[k] = t0; fin[k] = t0+len(sons[k])/SR; t0 = fin[k]+(.12 if k == "cd" else .2)
    total = t0+.4; n = int((total+1)*SR); mix = np.zeros(n, np.float32)
    for k in sons: i = int(deb[k]*SR); mix[i:i+len(sons[k])] += sons[k]*.9
    for j, f in enumerate((500, 500, 800)):
        i = int((deb["cd"]+j*.55)*SR); b = bip(f, .3); mix[i:i+len(b)] += b
    for k, f in (("o1", 700), ("o2", 800), ("o3", 900), ("rep", 1100)):
        i = int(deb[k]*SR); b = bip(f, .25); mix[i:i+len(b)] += b
    notes = [262, 330, 392, 330]
    for i in range(int(total*4)):
        s0 = int(i*SR*.25); b = bip(notes[i % 4], .22, .06); mix[s0:s0+len(b)] += b[:max(0, min(len(b), n-s0))]
    mix = np.clip(mix, -1, 1); wav = os.path.join(HERE, "_audio_d.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(total*SR)]*32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", sortie], stdin=subprocess.PIPE)
    cols = [(235, 70, 110), (40, 150, 240), (60, 190, 110)]
    for f in range(int(total*FPS)):
        t = f/FPS; im = fond(cfg["theme"], t); d = ImageDraw.Draw(im, "RGBA")
        texte(d, (W/2, 130), "DEVINETTE", 60, (255, 255, 255), 8)
        k = pop((t-deb["q"])/.5)
        d.rounded_rectangle((70, 220, 1010, 560), 50, fill=(255, 255, 255, 235), outline=(20, 12, 40), width=8)
        d.multiline_text((540, 390), "\n".join(textwrap.wrap(cfg["question"], 24)), font=font(int(66*k)), anchor="mm", fill=(20, 12, 40), align="center", spacing=10)
        resu = t >= deb["rep"]
        for num in (1, 2, 3):
            kk = ease((t-deb["q"]-.5-.2*num)/.3); x = W/2+(1 if num % 2 else -1)*(1-kk)*900
            act = deb["o%d" % num] <= t < fin["o%d" % num]+.1
            ech = 1+.05*math.sin(t*14) if act else 1.0; fade = 1.0
            if resu:
                if num == rep: ech = 1.07+.03*math.sin(t*8)
                else: fade = max(.25, 1-(t-deb["rep"])*2)
            carte(im, x, 540+num*260, 900, 240, cols[num-1], num, cfg["options"][num-1], ech, act or (resu and num == rep), fade)
        d = ImageDraw.Draw(im, "RGBA")
        if deb["cd"] <= t < fin["cd"]+.2:
            idx = min(2, int((t-deb["cd"])/.55)); texte(d, (W/2, 1000), str(3-idx), int(380*pop(((t-deb["cd"]) % .55)/.4)), (255, 255, 255), 22)
        if deb["vote"] <= t < deb["cd"]:
            d.rounded_rectangle((120, 1480, 960, 1600), 40, fill=(255, 255, 255, 240), outline=(20, 12, 40), width=7)
            d.text((540, 1540), "Écris 1, 2 ou 3 !", font=font(72), anchor="mm", fill=(20, 12, 40))
        if resu: confettis(d, deb["rep"], t, cfg["theme"])
        hum = "wow" if (resu or deb["o1"] <= t < deb["vote"]) else "normal"
        perso(d, 190, 1700, t, hum, .75)
        cur = next((kk for kk, *_ in reversed(lgn) if t >= deb[kk]), "q")
        sub = {"rep": cfg["reponse"], "fait": cfg["fait"], "suite": "Abonne-toi pour la prochaine devinette !"}.get(cur)
        if sub: texte(d, (W/2+90, 1830), "\n".join(textwrap.wrap(sub, 34)), 44, (255, 255, 255), 8, spacing=4)
        d.rectangle((0, 0, W*t/total, 14), fill=(255, 235, 60))
        ff.stdin.write(im.convert("RGB").tobytes())
    ff.stdin.close(); ff.wait(); print("durée", round(total, 1), "OK")

if __name__ == "__main__":
    faire_devinette(json.load(open(sys.argv[1])), sys.argv[2])
