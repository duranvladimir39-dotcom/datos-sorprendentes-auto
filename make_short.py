#!/usr/bin/env python3
"""make_short.py — Pipeline automático de Shorts para Datos Sorprendentes.

Uso:
    python3 make_short.py "los tiburones son más viejos que los árboles"
    python3 make_short.py --topic tiburones
    python3 make_short.py "un tema nuevo" --facts mis-datos.json

Pasos que automatiza (el mismo método probado en los Shorts de la Tierra
y en el capítulo 19 de Mecarielo):
  1. Guion: gancho en los primeros 3 segundos + 3 datos + pregunta final.
  2. Narración: voz grave en español (TTS, voz avocado_v2), frase por frase.
  3. Imágenes: fotos reales de Wikimedia Commons (sin clave), una por escena.
  4. Música: pista épica de fondo, bajita, con la narración por encima.
  5. Subtítulos: blancos, grandes (72 pt), sincronizados con la narración.
  6. Ensamblaje: video vertical 9:16 1080x1920 con ffmpeg (Ken Burns).

Salida: output/<slug>/datos-sorprendentes-<slug>-short.mp4 (sin publicar).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
VOICE = "avocado_v2:vd2_r8_rep5k_2798_v068_28k_g5k"
TTS = "/opt/hatch/bin/tts"
GAP = 0.30          # silencio entre frases
LEAD = 0.5          # silencio antes de la primera frase
TAIL = 0.8          # silencio al final (tarjeta de cierre)
FPS = 24
CHUNK = 2.5         # segundos por toma (cambios de escena rápidos)
MUSIC = os.path.join(BASE, "assets", "music-epic.mp3")
MUSIC_VOL = 0.08    # música bajita, narración por encima
UA = {"User-Agent": "DatosSorprendentes-AutoShort/1.0 (educational video pipeline)"}


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text[:48] or "short"


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print("FALLÓ:", " ".join(cmd))
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit(1)
    return r


def dur(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def load_topics():
    with open(os.path.join(BASE, "topics.json"), encoding="utf-8") as f:
        return json.load(f)


def find_topic(topics, text):
    key = slugify(text)
    if key in topics:
        return key, topics[key]
    low = text.lower()
    for k, t in topics.items():
        if any(w in low for w in t.get("keywords", [])):
            return k, t
    return None, None


def write_draft(out_dir, topic_text):
    """Tema sin datos verificados: deja guion borrador + datos.md y se detiene."""
    os.makedirs(out_dir, exist_ok=True)
    guion = (
        f"GANCHO (primeros 3 segundos): ¡{topic_text.capitalize()}!\n\n"
        "DATO 1: [pendiente de verificar]\n"
        "DATO 2: [pendiente de verificar]\n"
        "DATO 3: [pendiente de verificar]\n\n"
        "CIERRE: ¿Qué otro dato te sorprende? Déjalo en los comentarios "
        "y suscríbete a Datos Sorprendentes.\n"
    )
    with open(os.path.join(out_dir, "guion.txt"), "w", encoding="utf-8") as f:
        f.write(guion)
    with open(os.path.join(out_dir, "datos.md"), "w", encoding="utf-8") as f:
        f.write(f"# Datos por verificar — {topic_text}\n\n"
                "Este tema todavía no está en la biblioteca de temas verificados.\n\n"
                "1. Escribe los 3 datos con sus números exactos y de dónde salen.\n"
                "2. Crea un archivo de datos o agrégalos a topics.json (mira el ejemplo\n"
                "   de `tiburones` en topics.json).\n"
                "3. Vuelve a correr: python3 make_short.py \""
                + topic_text + "\"\n")
    print(f"\nTema nuevo: no hay datos verificados para '{topic_text}'.")
    print(f"Borrador guardado en {out_dir}/guion.txt y {out_dir}/datos.md")
    print("Revisa y completa los datos, y vuelve a correr el comando.")
    sys.exit(0)


# ---------------------------------------------------------------- imágenes
def commons_search(query, limit=5):
    """Busca fotos en Wikimedia Commons y devuelve URLs de miniaturas 1200px."""
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": "6",
        "gsrlimit": str(limit), "prop": "imageinfo",
        "iiprop": "url|size|extmetadata", "iiurlwidth": "1200",
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    last_err = None
    for attempt in range(3):  # la búsqueda de Commons a veces dice "too busy"
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            if "error" in data:
                raise RuntimeError(data["error"].get("info", "error de Commons"))
            out = []
            # Descarta diagramas, mapas y fósiles salvo que la búsqueda los pida:
            # para un Short documental queremos fotos, no láminas.
            bad = ["fossil", "tooth", "teeth", "diagram", "map", "skeleton",
                   "chart", "evolution", "skeletal"]
            qlow = query.lower()
            for page in (data.get("query", {}).get("pages", {}) or {}).values():
                info = (page.get("imageinfo") or [{}])[0]
                thumb = info.get("thumburl") or info.get("url")
                w, h = info.get("width", 0), info.get("height", 0)
                title = (page.get("title", "") or "").lower()
                if thumb and w >= 800 and h >= 600:
                    if any(b in title for b in bad) and not any(b in qlow for b in bad):
                        continue
                    aspect = w / h
                    if 0.7 <= aspect <= 2.4:  # foto normal, no panorámica ni lámina
                        out.append({"url": thumb, "width": w, "height": h,
                                    "title": page.get("title", ""),
                                    "score": abs(aspect - 1.78)})
            out.sort(key=lambda c: c["score"])
            return out
        except Exception as e:
            last_err = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Commons no respondió: {last_err}")


def openverse_search(query, limit=5):
    """Respaldo: fotos libres de Openverse (api.openverse.org, sin clave)."""
    params = {"q": query, "license_type": "commercial",
              "page_size": str(limit), "filter_dead": "false"}
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    out = []
    for item in data.get("results", []):
        img = item.get("url")
        if img and (img.lower().endswith((".jpg", ".jpeg", ".png"))):
            out.append({"url": img, "width": 1200, "height": 800,
                        "title": item.get("title", "")})
    return out


def download(url, dest):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
        f.write(resp.read())
    return os.path.getsize(dest) > 10000


def fetch_images(scenes, img_dir):
    """Una foto real por escena. Si una descarga falla, reutiliza la anterior."""
    os.makedirs(img_dir, exist_ok=True)
    paths, last = [], None
    for i, scene in enumerate(scenes):
        dest = os.path.join(img_dir, f"scene{i:02d}.jpg")
        ok = False
        if os.path.exists(dest) and os.path.getsize(dest) > 10000:
            ok = True
        else:
            cands = []
            try:
                cands = commons_search(scene["query"])
            except Exception as e:
                print(f"  Commons falló ({scene['query']}): {e}")
            if not cands:
                try:
                    cands = openverse_search(scene["query"])
                    print(f"  (respaldo Openverse para '{scene['query']}')")
                except Exception as e:
                    print(f"  Openverse falló ({scene['query']}): {e}")
            for cand in cands:
                try:
                    if download(cand["url"], dest):
                        ok = True
                        break
                except Exception as e:
                    print(f"  descarga fallida ({scene['query']}): {e}")
        if ok:
            last = dest
            print(f"  escena {i}: {scene['label']} -> {os.path.basename(dest)}")
        elif last:
            print(f"  escena {i}: sin foto, reutilizo la anterior ({scene['label']})")
            dest = last
        else:
            print(f"  escena {i}: SIN FOTO — se usará fondo azul (sin internet)")
            dest = None
        paths.append(dest)
    return paths


# ---------------------------------------------------------------- narración
def build_narration(cues, proj):
    """TTS frase por frase, recorte de silencios, concat con huecos y WAV exacto."""
    lines_dir = os.path.join(proj, "lines")
    trim_dir = os.path.join(proj, "lines_trim")
    os.makedirs(lines_dir, exist_ok=True)
    os.makedirs(trim_dir, exist_ok=True)
    timings, t = [], LEAD
    for i, cue in enumerate(cues):
        text = cue.replace(" | ", " ")
        raw = os.path.join(lines_dir, f"cue{i:02d}.mp3")
        if not os.path.exists(raw):
            run([TTS, "speak", "--voice", VOICE, "--language", "es",
                 "--speed", "110", "--output", raw, "--text-stdin"], input=text)
        trimmed = os.path.join(trim_dir, f"cue{i:02d}.mp3")
        if not os.path.exists(trimmed):
            run(["ffmpeg", "-y", "-v", "error", "-i", raw,
                 "-af", "silenceremove=start_periods=1:start_threshold=-45dB,"
                        "areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                 trimmed])
        d = dur(trimmed)
        timings.append({"cue": cue, "start": round(t, 3),
                        "end": round(t + d, 3), "dur": round(d, 3)})
        print(f"  frase {i:02d} {t:6.2f}-{t + d:6.2f} ({d:4.2f}s) {text[:55]}")
        t += d + GAP
    total = t - GAP + TAIL
    print(f"  narración total ~ {total:.2f}s")

    def silence(name, seconds):
        path = os.path.join(proj, name)
        if not os.path.exists(path):
            run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                 "anullsrc=r=44100:cl=stereo", "-t", str(seconds),
                 "-q:a", "9", "-acodec", "libmp3lame", path])
        return path
    silence("silence-lead.mp3", LEAD)
    silence("silence-gap.mp3", GAP)
    silence("silence-tail.mp3", TAIL)
    concat_list = os.path.join(proj, "concat.txt")
    with open(concat_list, "w") as f:
        f.write("file 'silence-lead.mp3'\n")
        for i in range(len(cues)):
            f.write(f"file 'lines_trim/cue{i:02d}.mp3'\n")
            if i < len(cues) - 1:
                f.write("file 'silence-gap.mp3'\n")
        f.write("file 'silence-tail.mp3'\n")
    mp3 = os.path.join(proj, "narration-timed.mp3")
    if not os.path.exists(mp3):
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
             "-i", concat_list, "-c", "copy", mp3])
    # WAV para duraciones exactas (el MP3 mete relleno y desincroniza)
    wav = os.path.join(proj, "narration-timed.wav")
    if not os.path.exists(wav):
        run(["ffmpeg", "-y", "-v", "error", "-i", mp3,
             "-ar", "44100", "-ac", "2", wav])
    with open(os.path.join(proj, "timings.json"), "w", encoding="utf-8") as f:
        json.dump({"timings": timings, "total": round(total, 3),
                   "gap": GAP, "lead": LEAD}, f, ensure_ascii=False, indent=2)
    return timings, total, wav


def build_subtitles(timings, proj):
    def ass_time(s):
        h = int(s // 3600); m = int((s % 3600) // 60); sec = s % 60
        return f"{h}:{m:02d}:{sec:05.2f}"
    ass = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080",
           "PlayResY: 1920", "WrapStyle: 0", "ScaledBorderAndShadow: yes",
           "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
           "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
           "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
           "Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Default,DejaVu Sans,72,&H00FFFFFF,&H000000FF,&H00000000,"
           "&H80000000,-1,0,0,0,100,100,0,0,1,3,0,2,60,60,180,1",
           "", "[Events]",
           "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
           "Effect, Text"]
    for tm in timings:
        txt = tm["cue"].replace(" | ", "\\N")
        ass.append(f"Dialogue: 0,{ass_time(tm['start'])},{ass_time(tm['end'])},"
                   f"Default,,0,0,0,,{txt}")
    path = os.path.join(proj, "subtitles.ass")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(ass) + "\n")
    return path


# ---------------------------------------------------------------- ensamblaje
def assemble(proj, timings, total, wav, scene_imgs, scenes, out_name):
    """Stills con Ken Burns + narración + música bajita + subtítulos, 1080x1920."""
    # segmentos: (imagen, inicio, fin) según los rangos de frases de cada escena
    segs = []
    for img, scene in zip(scene_imgs, scenes):
        c0, c1 = scene["cues"]
        segs.append((img, timings[c0]["start"], timings[c1]["end"]))
    segs[-1] = (segs[-1][0], segs[-1][1], total)  # última escena hasta el final
    chunks, prev_end = [], 0.0
    for img, _s, end in segs:
        dur_seg = end - prev_end
        prev_end = end
        rem, zoom_in = dur_seg, True
        while rem > 0.01:
            d = rem if rem <= CHUNK + 1.0 else CHUNK
            chunks.append((img, round(d, 3), zoom_in))
            zoom_in = not zoom_in
            rem -= d
    print(f"  {len(chunks)} tomas, video total "
          f"{sum(c[1] for c in chunks):.2f}s")

    inputs, filters, labels = [], [], []
    for i, (img, d, zin) in enumerate(chunks):
        if img is None:  # sin foto: fondo azul generado
            inputs += ["-f", "lavfi", "-i",
                       f"color=c=0x0b2a4a:s=1080x1920:d={d}:r={FPS}"]
        else:
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", str(d),
                       "-i", img]
        n = max(1, int(round(d * FPS)))
        z = (f"1+0.10*on/{n-1}" if zin else f"1.10-0.10*on/{n-1}") if n > 1 \
            else ("1" if zin else "1.10")
        filters.append(
            f"[{i}:v]zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=1:s=1080x1920:fps={FPS},setsar=1[v{i}]")
        labels.append(f"[v{i}]")
    n_in = len(chunks)
    inputs += ["-i", wav, "-stream_loop", "-1", "-i", MUSIC]
    narr_idx, mus_idx = n_in, n_in + 1
    ass_path = os.path.join(proj, "subtitles.ass").replace("'", "'\\''")
    filters.append("".join(labels) + f"concat=n={len(chunks)}:v=1:a=0,"
                   f"format=yuv420p,subtitles='{ass_path}'[vout]")
    filters.append(f"[{narr_idx}:a]loudnorm=I=-16:TP=-1.5:LRA=11[narr]")
    filters.append(f"[{mus_idx}:a]atrim=0:{total},volume={MUSIC_VOL},"
                   f"apad=whole_dur={total}[mus]")
    filters.append("[narr][mus]amix=inputs=2:duration=first:"
                   "dropout_transition=0:normalize=0[aout]")
    out = os.path.join(proj, out_name)
    cmd = ["ffmpeg", "-y"] + inputs + [
        "-filter_complex", ";".join(filters),
        "-map", "[vout]", "-map", "[aout]", "-t", str(total),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", out]
    print("  ensamblando con ffmpeg...")
    run(cmd)
    return out


# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description="Short automático Datos Sorprendentes")
    ap.add_argument("topic", nargs="?", help="tema, ej. 'los tiburones son más viejos que los árboles'")
    ap.add_argument("--topic", dest="topic_opt", default=None)
    ap.add_argument("--slug", default=None, help="nombre corto de la carpeta de salida")
    ap.add_argument("--images-dir", default=None, help="usar fotos propias en vez de Wikimedia")
    ap.add_argument("--facts", default=None, help="JSON con guion propio (cues, scenes, facts)")
    args = ap.parse_args()
    topic_text = args.topic_opt or args.topic
    if not topic_text:
        ap.error("falta el tema: python3 make_short.py \"los tiburones son más viejos que los árboles\"")
    slug = args.slug or slugify(topic_text)
    proj = os.path.join(BASE, "output", slug)
    os.makedirs(proj, exist_ok=True)

    topics = load_topics()
    key, topic = find_topic(topics, topic_text)
    if args.facts:
        with open(args.facts, encoding="utf-8") as f:
            topic = json.load(f)
        key = slug
    if topic is None:
        write_draft(proj, topic_text)  # se detiene aquí hasta verificar datos

    print(f"Tema: {topic['title']}  (carpeta output/{slug}/)")
    with open(os.path.join(proj, "guion.txt"), "w", encoding="utf-8") as f:
        f.write(topic["title"] + "\n\n")
        for i, cue in enumerate(topic["cues"]):
            f.write(f"{i:02d}. {cue.replace(' | ', ' ')}\n")
    with open(os.path.join(proj, "datos.md"), "w", encoding="utf-8") as f:
        f.write(f"# Datos verificados — {topic['title']}\n\n")
        for fact in topic.get("facts", []):
            f.write(f"- {fact}\n")
        f.write("\nFuentes:\n")
        for src in topic.get("sources", []):
            f.write(f"- {src}\n")

    print("1/4 narración...")
    timings, total, wav = build_narration(topic["cues"], proj)
    print("2/4 subtítulos...")
    build_subtitles(timings, proj)
    print("3/4 imágenes...")
    if args.images_dir:
        imgs = sorted(os.path.join(args.images_dir, f)
                      for f in os.listdir(args.images_dir)
                      if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
        scene_imgs = [imgs[min(i, len(imgs) - 1)] for i in range(len(topic["scenes"]))]
    else:
        scene_imgs = fetch_images(topic["scenes"], os.path.join(proj, "images"))
    print("4/4 ensamblaje...")
    out_name = f"datos-sorprendentes-{slug}-short.mp4"
    out = assemble(proj, timings, total, wav, scene_imgs, topic["scenes"], out_name)

    r = run(["ffprobe", "-v", "error", "-show_entries",
             "format=duration,size", "-show_entries",
             "stream=width,height,codec_name,codec_type",
             "-of", "default=noprint_wrappers=1", out])
    print("\nLISTO (sin publicar):", out)
    print(r.stdout)
    for t in (1.0, total / 2, total - 1.5):
        run(["ffmpeg", "-y", "-v", "error", "-ss", str(round(t, 2)),
             "-i", out, "-frames:v", "1",
             os.path.join(proj, f"check-{t:.0f}s.jpg")])
    print("Revisión visual: check-1s.jpg, check-%ds.jpg, check-%ds.jpg en %s"
          % (total / 2, total - 1.5, proj))


if __name__ == "__main__":
    main()
