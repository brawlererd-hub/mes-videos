#!/usr/bin/env python3
"""Format court : question dès la 1re image, voix dès 0,05 s, 12-17 s. Devinette (3 choix) ou vrai/faux (2 choix)."""
import math, os, sys, json, wave, subprocess, textwrap
import numpy as np
from PIL import Image, ImageDraw
from moteur2d import *

def faire(cfg, sortie):
    opts = cfg["options"]; n_o = len(opts); rep = cfg["bonne"]
    lgn = [("q", cfg["question"], 1.18)]
    if n_o == 3: lgn += [("o%d" % (i+1), ["Un", "Deux", "Trois"][i] + " : " + cfg["parle"][i], 1.25) for i in range(3)]
    lgn += [("cd", "Trois. Deux. Un.", 1.0), ("rep", cfg["reponse"], 1.12), ("fait", cfg["fait"], 1.12), ("suite", "Abonne-toi !", 1.15)]
    sons = {k: voix(tx, v) for k, tx, v in lgn}
    t0 = .05; deb = {}; fin = {}
    for k, tx, v in lgn: deb[k] = t0; fin[k] = t0+len(sons[k])/SR; t0 = fin[k]+(.08 if k in ("cd", "q") else .12)
    if n_o == 2: deb["vote_dbt"] = fin["q"]
    total = t0+.3; n = int((total+1)*SR); mix = np.zeros(n, np.float32)
    for k in sons: i = int(deb[k]*SR); mix[i:i+len(sons[k])] += sons[k]*.9
    for j, f in enumerate((500, 500, 800)):
        i = int((deb["cd"]+j*.45)*SR); b = bip(f, .3); mix[i:i+len(b)] += b
    i = int(deb["rep"]*SR); b = bip(1100, .3); mix[i:i+len(b)] += b
    notes = [330, 392, 494, 392]
    for i in range(int(total*4)):
        s0 = int(i*SR*.25); b = bip(notes[i % 4], .2, .06); mix[s0:s0+len(b)] += b[:max(0, min(len(b), n-s0))]
    mix = np.clip(mix, -1, 1); wav = os.path.join(HERE, "_audio_c.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix[:int(total*SR)]*32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                           "-af", "loudnorm=I=-14:TP=-1.5", "-ar", "44100", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", sortie], stdin=subprocess.PIPE)
    cols = [(235, 70, 110), (40, 150, 240), (60, 190, 110)]
    if n_o == 2: cols = [(60, 190, 110), (235, 70, 110)] if opts[0] == "VRAI" else cols
    for f in range(int(total*FPS)):
        t = f/FPS; im = fond(cfg["theme"], t); d = ImageDraw.Draw(im, "RGBA")
        zoom = 1+.015*math.sin(t*3)
        qs = textwrap.wrap(cfg["question"], 18 if len(cfg["question"]) > 40 else 20)
        d.rounded_rectangle((50, 130, 1030, 130+120+len(qs)*105), 60, fill=(255, 255, 255, 240), outline=(20, 12, 40), width=9)
        d.multiline_text((540, 130+(120+len(qs)*105)/2), "\n".join(qs), font=font(int(84*zoom)), anchor="mm", fill=(20, 12, 40), align="center", spacing=14)
        resu = t >= deb["rep"]
        top = 130+120+len(qs)*105+110
        h_c = 300 if n_o == 2 else 250; gap = h_c+40
        for num in range(1, n_o+1):
            act = n_o == 3 and deb["o%d" % num] <= t < fin["o%d" % num]+.08
            ech = 1+.05*math.sin(t*14) if act else 1.0; fade = 1.0
            if resu:
                if num == rep: ech = 1.07+.03*math.sin(t*8)
                else: fade = max(.2, 1-(t-deb["rep"])*2.5)
            carte(im, W/2, top+(num-1)*gap+h_c/2, 900, h_c, cols[num-1], num, opts[num-1], ech, act or (resu and num == rep), fade)
        d = ImageDraw.Draw(im, "RGBA")
        if deb["cd"] <= t < fin["cd"]+.15:
            idx = min(2, int((t-deb["cd"])/.45)); texte(d, (W/2, 1000), str(3-idx), int(380*pop(((t-deb["cd"]) % .45)/.35)), (255, 255, 255), 22)
        if t < deb["rep"] and not (deb["cd"] <= t < fin["cd"]+.15):
            d.rounded_rectangle((140, 1660, 940, 1770), 40, fill=(255, 255, 255, 240), outline=(20, 12, 40), width=7)
            d.text((540, 1715), "Écris 1, 2 ou 3 !" if n_o == 3 else "Écris 1 (vrai) ou 2 (faux) !", font=font(60 if n_o == 3 else 50), anchor="mm", fill=(20, 12, 40))
        if resu: confettis(d, deb["rep"], t, cfg["theme"])
        if t >= deb["fait"]:
            texte(d, (W/2, 1700), "\n".join(textwrap.wrap(cfg["fait"], 30)), 46, (255, 255, 255), 8, spacing=4)
        if t >= deb["suite"]:
            d.rounded_rectangle((200, 1790, 880, 1890), 40, fill=(255, 235, 60), outline=(20, 12, 40), width=7)
            d.text((540, 1840), "ABONNE-TOI !", font=font(62), anchor="mm", fill=(20, 12, 40))
        d.rectangle((0, 0, W*t/total, 14), fill=(255, 235, 60))
        ff.stdin.write(im.convert("RGB").tobytes())
    ff.stdin.close(); ff.wait(); print("durée", round(total, 1), "OK")

if __name__ == "__main__":
    faire(json.load(open(sys.argv[1])), sys.argv[2])
