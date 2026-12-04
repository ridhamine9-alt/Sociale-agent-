import argparse
import os
import time
from datetime import datetime

import yaml
from dotenv import load_dotenv

from agent.publishers import PublishError
from agent.scheduler import Scheduler
from agent.storage import Storage

load_dotenv()


def load_config():
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def cmd_run(config):
    scheduler = Scheduler(config)
    print(f"[run] mode={config['mode']} slots={config['slots']}")
    while True:
        try:
            scheduler.tick()
        except PublishError as e:
            print(f"[run] erreur: {e}")
        time.sleep(30)


def cmd_queue(config):
    storage = Storage(config)
    queue = storage.queue()
    if not queue:
        print("File vide.")
        return
    for p in queue:
        print(f"#{p['id']} [{p['status']}] {p['video_path']} -> {', '.join(p['platforms'])}")
        print(f"    légende: {p['caption']}")


def cmd_approve(config, post_id):
    storage = Storage(config)
    queue = storage.queue()
    post = next((p for p in queue if p["id"] == post_id), None)
    if not post:
        print(f"Aucun post #{post_id}.")
        return
    scheduler = Scheduler(config)
    scheduler.publish_post(post)
    if post["status"] == "published":
        storage.mark_published(os.path.basename(post["video_path"]))
    storage.save_queue(queue)
    print(f"Post #{post_id}: {post['status']}")


def cmd_stats(config):
    import csv
    import requests

    storage = Storage(config)
    token = os.environ.get("IG_ACCESS_TOKEN")
    user_id = os.environ.get("IG_USER_ID")
    rows = []
    for p in storage.queue():
        ig_id = p.get("results", {}).get("instagram", {}).get("id")
        metrics = {}
        if ig_id and token and user_id:
            r = requests.get(
                f"https://graph.facebook.com/v21.0/{ig_id}/insights",
                params={"metric": "reach,likes,comments,shares,saved", "access_token": token},
                timeout=30,
            )
            for item in r.json().get("data", []):
                metrics[item["name"]] = item["values"][0]["value"]
        rows.append({"post_id": p["id"], "platform": "instagram", "ig_media_id": ig_id, **metrics})
    if rows:
        with open(config["analytics_file"], "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"Métriques écrites dans {config['analytics_file']}")
    else:
        print("Aucun post publié Instagram à analyser.")


def cmd_generate(config):
    from agent.generator import generate_next_video

    path = generate_next_video(config)
    if not path:
        print("Une vidéo non publiée est déjà disponible dans videos/.")
    else:
        print(f"Générée: {path}")


def cmd_check(config):
    from agent.checks import run_all

    ok = run_all(config)
    if not ok:
        print("\nCorrige les éléments ⚠️ ci-dessus — seuls les ✅ seront utilisés.")


def cmd_tick(config):
    fired = Scheduler(config).tick()
    print(f"Créneaux déclenchés: {fired or 'aucun'}")


def cmd_setup_ig(config):
    from agent.igsetup import run_setup

    run_setup()


def main():
    parser = argparse.ArgumentParser(description="Agent de publication multi-plateformes")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("run")
    sub.add_parser("queue")
    approve = sub.add_parser("approve")
    approve.add_argument("post_id", type=int)
    sub.add_parser("stats")
    sub.add_parser("generate")
    sub.add_parser("check")
    sub.add_parser("tick")
    sub.add_parser("setup-ig")
    args = parser.parse_args()

    config = load_config()
    commands = {
        "run": lambda: cmd_run(config),
        "queue": lambda: cmd_queue(config),
        "approve": lambda: cmd_approve(config, args.post_id),
        "stats": lambda: cmd_stats(config),
        "generate": lambda: cmd_generate(config),
        "check": lambda: cmd_check(config),
        "tick": lambda: cmd_tick(config),
        "setup-ig": lambda: cmd_setup_ig(config),
    }
    commands[args.command]()


if __name__ == "__main__":
    main()
