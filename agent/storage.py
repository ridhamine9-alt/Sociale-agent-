import json
import os
import random
import string
from datetime import datetime, timezone


class Storage:
    def __init__(self, config):
        self.config = config

    def _read(self, path, default):
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return default

    def _write(self, path, data):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def published_videos(self):
        return self._read(self.config["state_file"], [])

    def mark_published(self, video_name):
        done = self.published_videos()
        done.append(video_name)
        self._write(self.config["state_file"], done)

    def queue(self):
        return self._read(self.config["queue_file"], [])

    def save_queue(self, queue):
        self._write(self.config["queue_file"], queue)

    def next_post_id(self, queue):
        return max((p["id"] for p in queue), default=0) + 1

    def next_video(self):
        videos_dir = self.config["videos_dir"]
        done = set(self.published_videos())
        if not os.path.isdir(videos_dir):
            return None
        for name in sorted(os.listdir(videos_dir)):
            if name.lower().endswith((".mp4", ".mov", ".m4v")) and name not in done:
                return os.path.join(videos_dir, name)
        return None

    def build_caption(self, video_path):
        title = os.path.splitext(os.path.basename(video_path))[0].replace("_", " ").replace("-", " ")
        templates = self.config["caption"]["templates"]
        hashtags = self.config["caption"]["hashtags"]
        return random.choice(templates).format(title=title, hashtags=hashtags)


def new_post(post_id, video_path, caption, platforms):
    return {
        "id": post_id,
        "ref": "".join(random.choices(string.ascii_lowercase + string.digits, k=8)),
        "video_path": video_path,
        "caption": caption,
        "platforms": platforms,
        "status": "pending_approval",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "results": {},
    }
