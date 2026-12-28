# Shorts automáticos — Datos Sorprendentes

Un programa que convierte un tema corto en un Short terminado, con el estilo
del canal: gancho fuerte al inicio, voz grave de documental, música bajita,
subtítulos grandes y final invitando a comentar y suscribirse.

## Cómo se usa (un solo comando)

```bash
cd ~/workspace/video-projects/datos-sorprendentes-auto
python3 make_short.py "los tiburones son más viejos que los árboles"
```

El video terminado queda en:

```
output/los-tiburones-son-mas-viejos-que-los-arboles/datos-sorprendentes-los-tiburones-son-mas-viejos-que-los-arboles-short.mp4
```

**Nada se publica solo.** El video solo se guarda en esa carpeta para que
Vladimir lo revise primero. Subirlo a YouTube o a Facebook se hace aparte,
con su aprobación.

## Temas que ya funcionan (con datos verificados)

| Tema | Comando |
|---|---|
| Tiburones más viejos que los árboles | `python3 make_short.py "los tiburones son más viejos que los árboles"` |
| El pulpo: 3 corazones y sangre azul | `python3 make_short.py "el pulpo tiene tres corazones y sangre azul"` |
| La miel nunca caduca | `python3 make_short.py "la miel nunca caduca"` |

Los datos de cada tema están en `topics.json` y se copian a `datos.md`
en la carpeta de salida, con sus fuentes, para revisarlos antes de usar
el video.

## Un tema nuevo

Si el tema no está en la biblioteca, el programa **no inventa datos**:
crea un borrador (`guion.txt` y `datos.md`) en `output/<tema>/` y se
detiene. Completa los 3 datos con sus números exactos, agrégalos a
`topics.json` (copia la estructura del tema `tiburones`: `cues`,
`scenes` con la búsqueda de foto de cada escena, `facts` y `sources`),
y vuelve a correr el comando.

También puedes pasar tu propio guion en JSON:

```bash
python3 make_short.py "mi tema" --facts mi-guion.json
```

## Qué necesita (todo ya está en este entorno, sin claves nuevas)

- `ffmpeg` y `ffprobe` (video y audio).
- `/opt/hatch/bin/tts` con la voz grave `avocado_v2` en español.
- Internet para descargar fotos reales de **Wikimedia Commons** (sin clave,
  fotos libres). Si no hay internet o una foto falla, se reutiliza la
  foto anterior; si no hay ninguna, se usa un fondo azul.
- La música está en `assets/music-epic.mp3` (la misma pista épica de los
  Shorts anteriores).

No pide contraseñas ni claves en el chat.

## Qué hace el programa, paso a paso

1. **Guion**: gancho en los primeros 3 segundos + datos + pregunta final.
2. **Narración**: voz grave en español, frase por frase, con pausas.
3. **Imágenes**: una foto real por escena, con movimiento lento (Ken Burns),
   cambiando cada ~2,5 segundos.
4. **Música**: pista épica bajita, con la narración por encima.
5. **Subtítulos**: blancos, grandes (72 pt), sincronizados con la voz.
6. **Video**: vertical 9:16, 1080x1920, unos 45–60 segundos.

## Archivos que deja en cada carpeta de salida

- `datos-sorprendentes-<tema>-short.mp4` — el video terminado.
- `guion.txt` — el guion usado.
- `datos.md` — los datos y sus fuentes, para revisarlos.
- `narration-timed.wav` — la narración completa.
- `subtitles.ass` y `timings.json` — subtítulos y tiempos.
- `images/` — las fotos descargadas.
- `check-1s.jpg`, `check-...s.jpg` — fotos del video para revisarlo rápido.

## Opciones útiles

```bash
python3 make_short.py "los tiburones son más viejos que los árboles" --slug tiburones
python3 make_short.py "mi tema" --images-dir ./mis-fotos   # usar fotos propias
```

## En Antigravity

Abre esta carpeta (`video-projects/datos-sorprendentes-auto`) como proyecto
en Antigravity y corre el mismo comando en su terminal. Antigravity no hace
el video por sí mismo: corre este programa, que es el que arma el video.
