"""Vérification des identifiants configurés, sans jamais afficher les secrets."""
import os

import requests

from .llm_script import _settings


def _result(ok, message):
    return {"ok": ok, "message": message}


def check_llm(config):
    s = _settings(config)
    if not s["api_key"]:
        return _result(False, "LLM_API_KEY manquant dans .env (optionnel)")
    try:
        r = requests.post(
            f"{s['base_url']}/chat/completions",
            headers={"Authorization": f"Bearer {s['api_key']}"},
            json={
                "model": s["model"],
                "messages": [{"role": "user", "content": "Réponds uniquement: OK"}],
                "max_tokens": 5,
            },
            timeout=s["timeout"],
        )
        if r.status_code == 200:
            return _result(True, f"clé valide ({s['model']} @ {s['base_url']})")
        if r.status_code in (401, 403):
            return _result(False, f"clé rejetée par {s['base_url']} (HTTP {r.status_code})")
        return _result(False, f"erreur {s['base_url']}: HTTP {r.status_code} {r.text[:120]}")
    except requests.RequestException as e:
        return _result(False, f"appel impossible vers {s['base_url']}: {e}")


def check_tiktok():
    token = os.environ.get("TIKTOK_ACCESS_TOKEN")
    if not token:
        return _result(False, "TIKTOK_ACCESS_TOKEN manquant dans .env")
    try:
        r = requests.get(
            "https://open.tiktokapis.com/v2/user/info/",
            params={"fields": "open_id,display_name"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        if r.status_code == 200:
            data = r.json().get("data", {}).get("user", {})
            return _result(True, f"compte: {data.get('display_name', 'inconnu')}")
        if r.status_code in (401, 403):
            return _result(False, f"token invalide ou expiré (HTTP {r.status_code})")
        return _result(False, f"erreur API TikTok: HTTP {r.status_code} {r.text[:120]}")
    except requests.RequestException as e:
        return _result(False, f"appel impossible vers TikTok: {e}")


def check_instagram():
    token = os.environ.get("IG_ACCESS_TOKEN")
    user_id = os.environ.get("IG_USER_ID")
    if not token or not user_id:
        return _result(False, "IG_ACCESS_TOKEN / IG_USER_ID manquants dans .env")
    try:
        r = requests.get(
            f"https://graph.facebook.com/v21.0/{user_id}",
            params={"fields": "username,followers_count", "access_token": token},
            timeout=30,
        )
        if r.status_code == 200:
            data = r.json()
            return _result(
                True,
                f"@{data.get('username', '?')} — {data.get('followers_count', '?')} abonnés",
            )
        if r.status_code in (401, 403):
            return _result(False, f"token invalide ou expiré (HTTP {r.status_code})")
        return _result(False, f"erreur API Meta: HTTP {r.status_code} {r.text[:120]}")
    except requests.RequestException as e:
        return _result(False, f"appel impossible vers Meta: {e}")


def run_all(config):
    checks = [
        ("LLM", lambda: check_llm(config)),
        ("TikTok", check_tiktok),
        ("Instagram", check_instagram),
    ]
    all_ok = True
    for name, fn in checks:
        res = fn()
        state = "✅" if res["ok"] else "⚠️ "
        print(f"{state} {name:10s} {res['message']}")
        all_ok = all_ok and res["ok"]
    return all_ok
