"""Scripts vidéo générés par LLM (API compatible OpenAI : Mistral, OpenAI, etc.)."""
import json
import os
import random
import re

import requests

from .generator import TOPICS

SYSTEM_PROMPT = (
    "Tu es un scénariste expert de vidéos courtes virales (TikTok, Reels, Snap). "
    "Pour le sujet donné, écris un script en français, percutant, oral, sans intro "
    "inutile. Réponds STRICTEMENT en JSON avec les clés: "
    '"title" (max 80 caractères), "hook" (1 phrase d\'accroche choc), '
    '"lines" (3 à 4 phrases courtes de max 100 caractères chacune), "cta" (1 appel à l\'action).'
)


def _settings(config):
    gen = config.get("generator", {}).get("llm", {})
    return {
        "api_key": os.environ.get("LLM_API_KEY", ""),
        "base_url": gen.get("base_url", "https://api.mistral.ai/v1").rstrip("/"),
        "model": gen.get("model", "mistral-small-latest"),
        "timeout": gen.get("timeout", 60),
    }


def llm_available(config):
    return bool(_settings(config)["api_key"])


def build_script_llm(config):
    """Retourne un dict {title, lines, topic} via LLM, ou None en cas d'échec."""
    s = _settings(config)
    if not s["api_key"]:
        return None

    topics_file = config.get("generator", {}).get("topics_file", "topics.txt")
    topics = TOPICS
    if os.path.exists(topics_file):
        with open(topics_file, "r", encoding="utf-8") as f:
            custom = [line.strip() for line in f if line.strip()]
        if custom:
            topics = custom
    topic = random.choice(topics)

    try:
        r = requests.post(
            f"{s['base_url']}/chat/completions",
            headers={"Authorization": f"Bearer {s['api_key']}"},
            json={
                "model": s["model"],
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Sujet: {topic}"},
                ],
                "temperature": 0.9,
                "response_format": {"type": "json_object"},
            },
            timeout=s["timeout"],
        )
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        print(f"[llm] échec de l'appel LLM: {e}")
        return None

    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", content, re.DOTALL)
        if not m:
            print("[llm] réponse LLM non JSON, fallback templates")
            return None
        data = json.loads(m.group(0))

    lines = [str(data.get("hook", "")).strip()]
    lines += [str(x).strip() for x in data.get("lines", [])]
    cta = str(data.get("cta", "")).strip()
    if cta:
        lines.append(cta)
    lines = [x for x in lines if x]
    if len(lines) < 2:
        print("[llm] script LLM trop court, fallback templates")
        return None

    return {"title": str(data.get("title", topic))[:80], "lines": lines, "topic": topic}
