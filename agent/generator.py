"""Génération de vidéos verticales : script -> voix off (TTS) -> montage FFmpeg."""
import os
import random
import re
import shutil
import subprocess
import textwrap
from datetime import datetime

TOPICS = [
    "3 astuces pour gagner du temps chaque jour",
    "Pourquoi ton cerveau adore la procrastination",
    "L'erreur que tout le monde fait avec son téléphone",
    "Une habitude de 5 minutes qui change ta journée",
    "Ce que les gens qui réussissent font dès le matin",
    "Le truc simple pour arrêter de scroll sans fin",
    "3 applications gratuites trop peu connues",
    "Pourquoi tu oublies ce que tu lis (et le fix)",
    "La règle des 2 minutes contre la flemme",
    "Ce que ton posture dit de toi en entretien",
]

HOOKS = [
    "Tu ne devineras jamais ça…",
    "Arrête tout et écoute bien.",
    "Personne ne te dit ça, pourtant…",
    "Ça m'a pris des mois à comprendre.",
    "Si tu fais ça, arrête tout de suite.",
]

CTAS = [
    "Abonne-toi pour la partie 2 👀",
    "Enregistre cette vidéo, tu vas en avoir besoin.",
    "Dis-moi en commentaire si tu savais !",
    "Partage à quelqu'un qui en a besoin.",
]


def _ffmpeg():
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return None


def _topics(config):
    topics_file = config.get("generator", {}).get("topics_file", "topics.txt")
    topics = TOPICS
    if os.path.exists(topics_file):
        with open(topics_file, "r", encoding="utf-8") as f:
            custom = [line.strip() for line in f if line.strip()]
        if custom:
            topics = custom
    return topics


def build_script(config):
    from .llm_script import build_script_llm

    script = build_script_llm(config)
    if script:
        print(f"[llm] script généré par LLM: {script['title']}")
        return script

    topic = random.choice(_topics(config))
    state_file = config["state_file"]
    used = []
    if os.path.exists(state_file):
        import json

        with open(state_file, "r", encoding="utf-8") as f:
            used = json.load(f)
    for _ in range(len(TOPICS)):
        candidate = random.choice(_topics(config))
        if candidate not in used:
            topic = candidate
            break

    lines = [
        random.choice(HOOKS),
        topic,
        "Voici comment, étape par étape.",
        random.choice(CTAS),
    ]
    title = topic[:80]
    return {"title": title, "lines": lines, "topic": topic}


def make_voiceover(script, audio_path, config):
    lang = config.get("generator", {}).get("language", "fr")
    try:
        from gtts import gTTS
    except ImportError:
        return False
    text = ". ".join(script["lines"])
    gTTS(text=text, lang=lang).save(audio_path)
    return os.path.getsize(audio_path) > 0


def _duration(ffmpeg, media_path):
    r = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", media_path],
        capture_output=True, text=True,
    )
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", r.stderr)
    if not m:
        return 0.0
    h, mn, s = m.groups()
    return int(h) * 3600 + int(mn) * 60 + float(s)


def _font():
    font = os.path.join("assets", "fonts", "DejaVuSans-Bold.ttf")
    return font if os.path.exists(font) else None


def _background(ffmpeg, duration, out_path):
    backgrounds_dir = "assets/backgrounds"
    bg_files = []
    if os.path.isdir(backgrounds_dir):
        bg_files = [
            os.path.join(backgrounds_dir, f)
            for f in os.listdir(backgrounds_dir)
            if f.lower().endswith((".mp4", ".mov", ".m4v"))
        ]
    if bg_files:
        return random.choice(bg_files), False
    subprocess.run(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi",
            "-i", f"gradients=s=1080x1920:d={duration:.2f}:c0=0x1a1a2e:c1=0x16213e:speed=0.02",
            "-t", f"{duration:.2f}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            out_path,
        ],
        check=True,
    )
    return out_path, True


def _wrap(line):
    return "\n".join(textwrap.wrap(line, width=24))


def make_video(script, voice_path, out_path, config):
    ffmpeg = _ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg introuvable (installe-le ou pip install imageio-ffmpeg)")

    has_voice = voice_path and os.path.exists(voice_path)
    duration = _duration(ffmpeg, voice_path) if has_voice else 0.0
    if duration < 3:
        duration = 12.0
        has_voice = False

    workdir = os.path.dirname(out_path)
    bg_path = os.path.join(workdir, f"bg_{os.path.basename(out_path)}")
    background, bg_generated = _background(ffmpeg, duration, bg_path)

    font = _font()
    filters = []
    n = len(script["lines"])
    seg = duration / n
    for i, line in enumerate(script["lines"]):
        textfile = os.path.join(workdir, f"txt_{i}_{os.path.basename(out_path)}.txt")
        with open(textfile, "w", encoding="utf-8") as f:
            f.write(_wrap(line))
        args = [
            f"drawtext=textfile={textfile}:fontsize=72:fontcolor=white:"
            f"text_align=center:x=(w-text_w)/2:y=h*0.30+{i}*160:"
            f"enable='between(t,{i * seg:.2f},{(i + 1) * seg:.2f})':"
            "box=1:boxcolor=black@0.45:boxborderw=24"
        ]
        if font:
            args[0] = args[0].replace("fontsize=72:", f"fontsize=72:fontfile={font}:")
        filters.append(args[0])

    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", background,
    ]
    if has_voice:
        cmd += ["-i", voice_path]
    cmd += [
        "-vf", ",".join(filters),
        "-t", f"{duration:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30",
    ]
    if has_voice:
        cmd += ["-c:a", "aac", "-b:a", "128k", "-shortest"]
    else:
        cmd += ["-an"]
    cmd += [out_path]
    subprocess.run(cmd, check=True)

    for i in range(n):
        txt = os.path.join(workdir, f"txt_{i}_{os.path.basename(out_path)}.txt")
        if os.path.exists(txt):
            os.remove(txt)
    if bg_generated and os.path.exists(bg_path):
        os.remove(bg_path)
    return out_path


def generate_next_video(config):
    from .storage import Storage

    storage = Storage(config)
    if storage.next_video():
        return None

    script = build_script(config)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = re.sub(r"[^a-z0-9]+", "_", script["title"].lower()).strip("_")[:50]
    out = os.path.join(config["videos_dir"], f"{stamp}_{slug}.mp4")
    os.makedirs(config["videos_dir"], exist_ok=True)

    voice_path = out.replace(".mp4", "_voice.mp3")
    has_voice = make_voiceover(script, voice_path, config)
    try:
        make_video(script, voice_path if has_voice else None, out, config)
        print(f"[generator] vidéo créée: {out}")
    finally:
        if os.path.exists(voice_path):
            os.remove(voice_path)
    return out
