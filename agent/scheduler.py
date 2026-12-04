from datetime import datetime

from .publishers import PublishError, get_publishers
from .storage import Storage, new_post


class Scheduler:
    def __init__(self, config):
        self.config = config
        self.storage = Storage(config)

    def tick(self, now=None):
        now = now or datetime.now()
        fired = []
        for slot in self.config["slots"]:
            hour, minute = (int(x) for x in slot.split(":"))
            if (now.hour, now.minute) == (hour, minute):
                if self._already_fired(slot, now.date()):
                    continue
                fired.append(slot)
                self._create_and_publish(slot, now)
        return fired

    def _already_fired(self, slot, date):
        return any(
            p.get("slot") == slot and p.get("date") == date.isoformat()
            for p in self.storage.queue()
        )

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

        if self.config["mode"] == "auto":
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
