from datetime import datetime
from zoneinfo import ZoneInfo

from .publishers import PublishError, get_publishers
from .storage import Storage, new_post

FIRE_WINDOW_MINUTES = 30


class Scheduler:
    def __init__(self, config):
        self.config = config
        self.storage = Storage(config)

    def _now(self):
        tz = ZoneInfo(self.config.get("timezone", "UTC"))
        return datetime.now(tz)

    def tick(self, now=None):
        now = now or self._now()
        fired = []
        for slot in self.config["slots"]:
            hour, minute = (int(x) for x in slot.split(":"))
            slot_dt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            delta = (now - slot_dt).total_seconds() / 60
            if 0 <= delta < FIRE_WINDOW_MINUTES and not self._already_fired(slot, now.date()):
                fired.append(slot)
                self._create_and_publish(slot, now)
        return fired

    def _already_fired(self, slot, date):
        return any(
            p.get("slot") == slot and p.get("date") == date.isoformat()
            for p in self.storage.queue()
        )

    def _mode(self):
        import os

        return os.environ.get("AGENT_MODE") or self.config["mode"]

    def _create_and_publish(self, slot, now):
        video = self.storage.next_video()
        if not video and self.config.get("generator", {}).get("enabled"):
            from .generator import generate_next_video

            try:
                video = generate_next_video(self.config)
            except Exception as e:
                print(f"[scheduler] génération impossible: {e}")
        if not video:
            print("[scheduler] aucune vidéo disponible (videos/ vide et génération désactivée)")
            return

        queue = self.storage.queue()
        post = new_post(
            self.storage.next_post_id(queue),
            video,
            self.storage.build_caption(video),
            ["tiktok", "instagram", "snapchat"],
        )
        post["slot"] = slot
        post["date"] = now.date().isoformat()

        if self._mode() == "auto":
            self.publish_post(post)
            self.storage.mark_published(video.split("/")[-1])
        else:
            print(f"[scheduler] post #{post['id']} en attente de validation: python main.py approve {post['id']}")

        queue.append(post)
        self.storage.save_queue(queue)

    def publish_post(self, post):
        errors = []
        for platform, publisher in get_publishers(post["platforms"]):
            try:
                result = publisher.publish(post["video_path"], post["caption"], self.config)
                post["results"][platform] = result
                print(f"[publish] {platform} OK -> {result.get('id') or result.get('note')}")
            except PublishError as e:
                post["results"][platform] = {"error": str(e)}
                errors.append(f"{platform}: {e}")
                print(f"[publish] {platform} ERREUR -> {e}")
        post["status"] = "published" if not errors else "partial" if post["results"] else "failed"
        return post
