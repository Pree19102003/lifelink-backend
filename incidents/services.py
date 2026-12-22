import hashlib
from django.db import connection
from django.conf import settings
from supabase import create_client

BUCKET = "incident-videos"
_client = None


def storage():
    global _client
    if _client is None:
        _client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_KEY)
    return _client.storage.from_(BUCKET)


def sha256_of_file(f):
    h = hashlib.sha256()
    for chunk in f.chunks():
        h.update(chunk)
    return h.hexdigest()


def sha256_of_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def upload_video(path, f, content_type):
    f.seek(0)
    storage().upload(path, f.read(), {"content-type": content_type})


def insert_incident(incident_id, lat, lng, video_path, video_hash, device_hash):
    # location is a map column, so we save it with raw SQL (longitude first, then latitude)
    with connection.cursor() as c:
        c.execute(
            """
            insert into incidents (id, location, video_path, video_hash, device_hash)
            values (%s, st_makepoint(%s, %s)::geography, %s, %s, %s)
            """,
            [str(incident_id), lng, lat, video_path, video_hash, device_hash],
        )