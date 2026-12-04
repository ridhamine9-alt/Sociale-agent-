import os

import requests


class PublishError(Exception):
    pass


class Publisher:
    platform = "base"

    def publish(self, video_path, caption, config):
        raise NotImplementedError


class InstagramPublisher(Publisher):
    platform = "instagram"

    def publish(self, video_path, caption, config):
        token = os.environ.get("IG_ACCESS_TOKEN")
        user_id = os.environ.get("IG_USER_ID")
        if not token or not user_id:
            raise PublishError("IG_ACCESS_TOKEN / IG_USER_ID manquants dans .env")

        base_url = config.get("ig", {}).get("public_base_url", "").rstrip("/")
        if not base_url:
            raise PublishError(
                "L'API Instagram exige une URL vidéo publique. "
                "Renseigne ig.public_base_url dans config.yaml."
            )

        video_url = f"{base_url}/{os.path.basename(video_path)}"
        api = f"https://graph.facebook.com/v21.0/{user_id}"

        r = requests.post(
            f"{api}/media",
            data={
                "media_type": "REELS",
                "video_url": video_url,
                "caption": caption,
                "share_to_feed": "true",
                "access_token": token,
            },
            timeout=60,
        )
        container = self._json(r).get("id")
        if not container:
            raise PublishError(f"Création du conteneur échouée: {r.text}")

        self._wait_container_ready(api, container, token)

        r = requests.post(
            f"{api}/media_publish",
            data={"creation_id": container, "access_token": token},
            timeout=60,
        )
        media_id = self._json(r).get("id")
        if not media_id:
            raise PublishError(f"Publication échouée: {r.text}")
        return {"platform": self.platform, "id": media_id}

    def _wait_container_ready(self, api, container, token, timeout=300):
        import time

        deadline = time.time() + timeout
        while time.time() < deadline:
            r = requests.get(
                f"{api}/{container}",
                params={"fields": "status_code", "access_token": token},
                timeout=30,
            )
            status = self._json(r).get("status_code")
            if status == "FINISHED":
                return
            if status == "ERROR":
                raise PublishError("Encodage Reels en erreur côté Meta")
            time.sleep(5)
        raise PublishError("Timeout d'encodage Reels")

    def _json(self, r):
        try:
            return r.json()
        except ValueError:
            raise PublishError(f"Réponse invalide de Meta ({r.status_code}): {r.text}")


class TikTokPublisher(Publisher):
    platform = "tiktok"
    CHUNK_SIZE = 64 * 1024 * 1024

    def publish(self, video_path, caption, config):
        token = os.environ.get("TIKTOK_ACCESS_TOKEN")
        if not token:
            raise PublishError("TIKTOK_ACCESS_TOKEN manquant dans .env")

        size = os.path.getsize(video_path)
        chunks = max(1, (size + self.CHUNK_SIZE - 1) // self.CHUNK_SIZE)
        privacy = config.get("tiktok", {}).get("privacy_level", "SELF_ONLY")

        r = requests.post(
            "https://open.tiktokapis.com/v2/post/publish/video/init/",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "post_info": {"title": caption[:2200], "privacy_level": privacy},
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": size,
                    "chunk_size": min(self.CHUNK_SIZE, size),
                    "total_chunk_count": chunks,
                },
            },
            timeout=60,
        )
        data = self._json(r).get("data", {})
        upload_url = data.get("upload_url")
        publish_id = data.get("publish_id")
        if not upload_url or not publish_id:
            raise PublishError(f"Init TikTok échoué: {r.text}")

        self._upload_chunks(upload_url, video_path, size)

        self._wait_status(token, publish_id)
        return {"platform": self.platform, "id": publish_id}

    def _upload_chunks(self, upload_url, video_path, size):
        with open(video_path, "rb") as f:
            sent = 0
            while sent < size:
                chunk = f.read(self.CHUNK_SIZE)
                if not chunk:
                    break
                headers = {
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {sent}-{sent + len(chunk) - 1}/{size}",
                }
                r = requests.put(upload_url, data=chunk, headers=headers, timeout=600)
                if r.status_code not in (200, 201, 206):
                    raise PublishError(f"Upload TikTok échoué ({r.status_code}): {r.text}")
                sent += len(chunk)

    def _wait_status(self, token, publish_id, timeout=300):
        import time

        deadline = time.time() + timeout
        while time.time() < deadline:
            r = requests.post(
                "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
                headers={"Authorization": f"Bearer {token}"},
                json={"publish_id": publish_id},
                timeout=30,
            )
            data = self._json(r).get("data", {})
            status = data.get("status")
            if status == "PUBLISH_COMPLETE":
                return
            if status == "FAILED":
                raise PublishError(f"Publication TikTok échouée: {data}")
            time.sleep(5)
        raise PublishError("Timeout du statut TikTok")

    def _json(self, r):
        try:
            return r.json()
        except ValueError:
            raise PublishError(f"Réponse invalide de TikTok ({r.status_code}): {r.text}")


class SnapchatReminder(Publisher):
    """Snapchat n'expose aucune API organique publique : post manuel uniquement."""

    platform = "snapchat"

    def publish(self, video_path, caption, config):
        return {
            "platform": self.platform,
            "id": None,
            "note": f"Post manuel requis sur Snapchat: {video_path} — {caption}",
        }


def get_publishers(platforms):
    registry = {
        "instagram": InstagramPublisher(),
        "tiktok": TikTokPublisher(),
        "snapchat": SnapchatReminder(),
    }
    return [(p, registry[p]) for p in platforms if p in registry]
