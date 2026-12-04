"""Assistant de configuration Instagram : échange de token et identification du compte.

Usage local :
    python main.py setup-ig

Il faut disposer d'un token courte durée généré depuis l'explorateur de l'API Graph
(https://developers.facebook.com/tools/explorer) avec les permissions
instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement.
"""
import os

import requests

GRAPH = "https://graph.facebook.com/v21.0"


def _get(url, params):
    r = requests.get(url, params=params, timeout=30)
    try:
        return r.json()
    except ValueError:
        raise SystemExit(f"Réponse invalide de Meta (HTTP {r.status_code}): {r.text[:200]}")


def _prompt(label, env_name):
    value = os.environ.get(env_name, "").strip()
    if value:
        return value
    return input(f"{label} : ").strip()


def exchange_long_lived_token(app_id, app_secret, short_token):
    data = _get(
        f"{GRAPH}/oauth/access_token",
        {
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": short_token,
        },
    )
    token = data.get("access_token")
    if not token:
        raise SystemExit(f"❌ Échec de l'échange de token : {data.get('error', data)}")
    expires_in = data.get("expires_in")
    days = round(expires_in / 86400) if expires_in else "?"
    print(f"✅ Token longue durée obtenu (valide environ {days} jours)")
    return token


def find_instagram_account(long_token):
    data = _get(f"{GRAPH}/me/accounts", {"access_token": long_token, "fields": "name,instagram_business_account"})
    pages = data.get("data", [])
    if not pages:
        raise SystemExit(
            "❌ Aucune Page Facebook accessible par ce token. Vérifie que ta Page "
            "est bien rattachée à ton compte Facebook et que la permission "
            "pages_show_list a été accordée."
        )
    for page in pages:
        ig = page.get("instagram_business_account")
        if ig:
            ig_id = ig.get("id")
            info = _get(f"{GRAPH}/{ig_id}", {"fields": "username,followers_count", "access_token": long_token})
            print(f"✅ Compte Instagram trouvé : @{info.get('username')} ({info.get('followers_count')} abonnés)")
            print(f"   Page liée : {page.get('name')}")
            return ig_id
    raise SystemExit(
        "❌ Aucun compte Instagram Business lié. Convertis ton compte Instagram en "
        "compte Business/Creator (app Instagram → Paramètres → Type de compte) puis "
        "relie-le à ta Page Facebook (app Facebook → Paramètres → Comptes liés)."
    )


def verify_publish_permission(long_token, ig_id):
    data = _get(
        f"{GRAPH}/{ig_id}",
        {"fields": "name", "access_token": long_token, "metadata": "1"},
    )
    perms = [
        item.get("permission")
        for item in data.get("metadata", {}).get("permissions", [])
    ]
    if "instagram_content_publish" in perms:
        print("✅ Permission instagram_content_publish accordée")
        return True
    print("⚠️  Permission instagram_content_publish absente : régénère le token dans")
    print("    l'explorateur Graph en cochant instagram_content_publish.")
    return False


def run_setup():
    print("=== Configuration Instagram ===\n")
    app_id = _prompt("App ID de ton application Meta", "IG_APP_ID")
    app_secret = _prompt("App Secret de ton application Meta", "IG_APP_SECRET")
    short_token = _prompt("Token courte durée (explorateur Graph)", "IG_SHORT_TOKEN")

    long_token = exchange_long_lived_token(app_id, app_secret, short_token)
    ig_id = find_instagram_account(long_token)
    verify_publish_permission(long_token, ig_id)

    print("\n=== À copier dans les secrets GitHub ===")
    print("https://github.com/ridhamine9-alt/Sociale-agent-/settings/secrets/actions\n")
    print(f"IG_ACCESS_TOKEN={long_token}")
    print(f"IG_USER_ID={ig_id}")
    print(
        "\nNote : ce token s'affiche uniquement ici, dans ton terminal. Ne le colle"
        "\nni dans un fichier du dépôt, ni dans une conversation."
    )
