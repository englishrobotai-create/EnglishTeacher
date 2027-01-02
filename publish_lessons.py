"""Upload a prepared English lesson to Cloudinary and schedule verified Buffer channels."""
import argparse
import hashlib
import json
import os
import subprocess
import time
from datetime import date, datetime, time as clock, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

import requests

ISTANBUL = ZoneInfo("Europe/Istanbul")
ROOT = Path(__file__).resolve().parent
PUBLISH_HOURS = (17, 19)
WEBCAM_HOUR = 16
QUIZ_START = date(2026, 12, 28)
PROFILE_COVER_SERVICES = {"instagram", "tiktok"}
EVENING_SCHEDULE_START = date(2026, 12, 6)
FACEBOOK_START = date(2026, 12, 18)
NEW_SCHEDULE_START = date(2026, 12, 5)
CHANNELS = {
    "instagram": "6b0d77f68541f09ecbf5e9a5",
    "tiktok": "6b0d780e8541f09ecbf5eab8",
    "facebook": "6b24341fb77058c04000a672",
}
POST_FIELDS = "id text dueAt status schedulingType assets { source }"
MUTATION = """
mutation CreateLesson($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { %s } }
    ... on MutationError { message }
  }
}
""" % POST_FIELDS
MOVE_POST = """
mutation MoveEnglishLesson($input: EditPostInput!) {
  editPost(input: $input) {
    ... on PostActionSuccess { post { %s channelId } }
    ... on MutationError { message }
  }
}
""" % POST_FIELDS
POSTS = """
query LessonPosts($input: PostsInput!, $after: String) {
  posts(input: $input, first: 50, after: $after) {
    edges { node { %s } }
    pageInfo { hasNextPage endCursor }
  }
}
""" % POST_FIELDS
COVER_POST_FIELDS = POST_FIELDS.replace(
    "assets { source }", "assets { id source ... on VideoAsset { video { title thumbnailOffset } } }",
)
COVER_POSTS = POSTS.replace(POST_FIELDS, COVER_POST_FIELDS)
STATUS_POSTS = COVER_POSTS.replace("schedulingType assets", "schedulingType externalLink sentAt assets")
EDIT_COVER = """
mutation SetEnglishProfileCover($input: EditPostInput!) {
  editPost(input: $input) {
    ... on PostActionSuccess { post { %s channelId } }
    ... on MutationError { message }
  }
}
""" % COVER_POST_FIELDS


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Eksik GitHub Actions secret: {name}.")
    return value


def buffer(query, variables=None):
    headers = {"Authorization": "Bearer " + required("BUFFER_API_KEY")}
    # Queries can be repeated. An uncertain creation must be reconciled first.
    attempts = 1 if query.lstrip().startswith("mutation") else 3
    for attempt in range(attempts):
        try:
            response = requests.post(
                "https://api.buffer.com",
                headers=headers,
                json={"query": query, "variables": variables or {}},
                timeout=(10, 40),
            )
        except requests.RequestException:
            if attempt + 1 == attempts:
                raise RuntimeError("Buffer bağlantısı tamamlanamadı.") from None
        else:
            if response.ok:
                result = response.json()
                if result.get("errors"):
                    raise RuntimeError("Buffer GraphQL: " + result["errors"][0]["message"])
                return result["data"]
            if response.status_code not in {429, 500, 502, 503, 504} or attempt + 1 == attempts:
                raise RuntimeError(f"Buffer HTTP {response.status_code}.")
        time.sleep(2 ** attempt)
    raise RuntimeError("Buffer erişilemedi.")


def verified_channels(*, log_profiles=False, partial=False):
    accounts = buffer("{ account { organizations { id } } }")["account"]["organizations"]
    found = {}
    for account in accounts:
        organization = account["id"]
        query = """query Channels($input: ChannelsInput!) {
          channels(input: $input) {
            id service type isDisconnected isLocked isQueuePaused externalLink
          }
        }"""
        data = buffer(query, {"input": {"organizationId": organization}})
        for channel in data["channels"]:
            service = channel["service"]
            if service not in CHANNELS or channel["id"] != CHANNELS[service]:
                continue
            blocked = any(channel[key] for key in ("isDisconnected", "isLocked", "isQueuePaused"))
            if (blocked or (service == "instagram" and channel["type"] == "profile")
                    or (service == "facebook" and channel["type"] != "page")):
                if partial:
                    continue
                raise RuntimeError(f"{service} otomatik yayına hazır değil.")
            found[service] = organization
            if log_profiles and channel.get("externalLink"):
                link = urlsplit(channel["externalLink"])._replace(query="", fragment="").geturl()
                print(f"Buffer kanalı {service}: {link}")
    missing = CHANNELS.keys() - found.keys()
    if missing and not partial:
        raise RuntimeError("Buffer hesabında doğrulanamayan kanallar: " + ", ".join(sorted(missing)))
    return found


AB_START = date(2026, 12, 28)
AB_SERVICES = frozenset({"facebook", "tiktok"})


IG_AB_START = date(2026, 12, 29)


def ab_services(day):
    return AB_SERVICES | {"instagram"} if day >= IG_AB_START else AB_SERVICES


def ab_captions(day, data):
    if day >= IG_AB_START:
        data["captions"]["instagram"] = data["captions"]["facebook"]
    return data


def load_ab_card(day):
    """One passive video, with the answer in the post text on all active channels."""
    if day < AB_START:
        raise ValueError("A/B yayın başlangıcı öncesi.")
    path = ROOT / "morning-ab" / f"{day}-10.json"
    video = path.with_suffix(".mp4")
    data = json.loads(path.read_text(encoding="utf-8"))
    choices, key, captions = data["choices"], data["key"], data["captions"]
    if (data["day"] != str(day) or key not in ("A", "B") or len(choices) != 2
            or not all(x.startswith(f"{letter}) ") and x[3:].strip() for letter, x in zip("AB", choices))
            or choices[0][3:].casefold() == choices[1][3:].casefold()
            or data["phrase"] != choices["AB".index(key)][3:]
            or not data["translation"].strip() or not data["explanation"].strip()
            or not 1 <= len(data["youtube_title"]) <= 100
            or set(captions) != AB_SERVICES | {"youtube"}
            or hashlib.sha256(video.read_bytes()).hexdigest() != data["sha256"]):
        raise ValueError("A/B dosyası, soru veya yanıt anahtarı eşleşmedi.")
    if data.get("narration") != {"version": "en-AB-v1", "choices": choices}:
        raise ValueError("İki şık için onaylı İngilizce seslendirme eksik.")
    for text in captions.values():
        if (not all(s in text for s in [*choices, data["translation"], data["explanation"], f"✅ Doğru cevap {key}."])
                or text.count("✅ Doğru cevap ") != 1 or text.index(choices[1]) > text.index("✅ Doğru cevap ")
                or any(s in text.lower() for s in ("oy ver", "tıkla", "21.30", "21:30", "dokun"))):
            raise ValueError("A/B gönderisinde soru ve açıklama eşleşmiyor.")
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_name,width,height,channels,sample_rate,bit_rate,duration",
        "-of", "json", str(video)], text=True))
    tracks = [x for x in info["streams"] if x["codec_name"] == "aac"]
    if (len(tracks) != 1 or tracks[0].get("channels") != 2 or tracks[0].get("sample_rate") != "48000"
            or int(tracks[0].get("bit_rate", 0)) < 20000 or float(tracks[0].get("duration", 0)) < 9.95):
        raise ValueError("Sesli A/B kartı için uygun ses akışı bulunamadı.")
    if (abs(float(info["format"]["duration"]) - 10) > .05
            or not any(s.get("width") == 1080 and s.get("height") == 1920 and s["codec_name"] == "h264"
                       for s in info["streams"]) or not any(s["codec_name"] == "aac" for s in info["streams"])):
        raise ValueError("A/B kartı 10 saniye, 1080×1920 ve H.264/AAC olmalı.")
    # A silent AAC track still has packets. Require sustained data during each
    # letter AND its sentence, at the cue points used in the approved export.
    packets = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "packet=pts_time,size",
        "-of", "json", str(video)], text=True)).get("packets", [])
    active = [float(p["pts_time"]) for p in packets if int(p["size"]) >= 75]
    for label, start in (("A", 2), ("B", 5)):
        if (sum(start <= t < start + .43 for t in active) < 6
                or sum(start + .8 <= t < start + 2.94 for t in active) < 18):
            raise ValueError(f"{label} şıkkı için harf veya cümle sesi yetersiz.")
    return ab_captions(day, data), video


def load_lesson(day, hour):
    if hour == 10:
        return load_ab_card(day)
    directory = ROOT / ("webcam-lessons" if hour == WEBCAM_HOUR else "lessons")
    quiz = hour == 20 and day >= QUIZ_START
    if hour == 21:
        directory = ROOT / "podcast-lessons"
    if quiz:
        directory = ROOT / "quiz-lessons"
    path = directory / f"{day}-{hour}.json"
    if day < NEW_SCHEDULE_START and hour == 19 and not path.exists():
        path = directory / f"{day}.json"
    video = path.with_suffix(".mp4")
    if not path.is_file() or not video.is_file():
        raise RuntimeError(f"{day} {slot_time(day, hour):%H:%M} için hazırlanmış ders JSON ve MP4 dosyaları gerekli.")
    raw = json.loads(path.read_text(encoding="utf-8"))
    for field in ("phrase", "translation"):
        if not isinstance(raw.get(field), str) or not raw[field].strip():
            raise RuntimeError(f"{path.name}: {field} boş veya geçersiz.")
    vocabulary = hour == 17 and day >= NEW_SCHEDULE_START
    field, count = ("words", 5) if vocabulary else ("examples", 2)
    duration = 20 if vocabulary and day >= EVENING_SCHEDULE_START else 15
    if hour == 21:
        duration = raw.get("duration")
        if type(duration) not in (int, float) or not 30 <= duration <= 40:
            raise RuntimeError("Podcast süresi 30–40 saniye olmalı.")
        if raw.get("date") != day.isoformat() or raw.get("hour") != 21:
            raise RuntimeError("Podcast tarihi veya saati uyuşmuyor.")
        checks = raw.get("quality")
        if not isinstance(checks, dict) or not all(checks.get(k) is True for k in
                ("eyes", "teeth", "lip_sync", "identity", "voice", "captions", "audio", "grid")):
            raise RuntimeError("Podcast kalite onayı eksik.")
        attempts = raw.get("attempts")
        if not isinstance(attempts, list) or not attempts or any(type(a) is not int or not 1 <= a <= 3 for a in attempts):
            raise RuntimeError("Podcast sahne denemeleri geçersiz.")
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        if raw.get("sha256") != digest:
            raise RuntimeError("Podcast dosyası kalite kontrolünden sonra değişmiş.")
        for other in directory.glob("*-21.json"):
            if other != path and json.loads(other.read_text(encoding="utf-8")).get("sha256") == digest:
                raise RuntimeError("Bu podcast daha önce kullanılmış.")
        offset = raw.get("cover_offset_ms")
        if type(offset) is not int or not 0 <= offset < duration * 1000:
            raise RuntimeError("Podcast kapak zamanı geçersiz.")
    if hour == WEBCAM_HOUR or quiz:
        count, duration = (3 if quiz else 4), 30
        offset = raw.get("cover_offset_ms")
        if offset is not None and (type(offset) is not int or not 0 <= offset < duration * 1000):
            raise RuntimeError(f"{path.name}: kapak karesi video süresi içinde olmalı.")
    entries = raw.get(field)
    if not isinstance(entries, list) or len(entries) != count or any(
        not isinstance(entry, dict)
        or any(not isinstance(entry.get(key), str) or not entry[key].strip()
               for key in ("english", "turkish"))
        for entry in entries
    ):
        raise RuntimeError(f"{field}: {count} İngilizce ve Türkçe karşılık gerekli.")
    if len({entry["english"].strip().casefold() for entry in entries}) != count:
        raise RuntimeError(f"{field}: tekrarlanan İngilizce içerik.")
    captions = raw.get("captions", {})
    if "facebook" not in captions:
        captions["facebook"] = captions.get("instagram")
    if any(not isinstance(captions.get(service), str) or not captions[service].strip()
           for service in (*CHANNELS, "youtube")):
        raise RuntimeError("Her kanal için bir açıklama gerekli.")
    title = raw.get("youtube_title", "")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
        raise RuntimeError("YouTube başlığı 1–100 karakter olmalı.")
    media = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_name,width,height", "-of", "json", str(video),
    ], text=True))
    if abs(float(media["format"]["duration"]) - duration) > 0.05:
        raise RuntimeError(f"Video süresi {duration} saniye olmalı.")
    if not any(s.get("width") == 1080 and s.get("height") == 1920 and s["codec_name"] == "h264"
               for s in media["streams"]) or not any(s["codec_name"] == "aac" for s in media["streams"]):
        raise RuntimeError("1080 × 1920 H.264 görüntü ve AAC ses gerekli.")
    return raw, video


def configure_cloudinary():
    value = required("CLOUDINARY_URL").strip("\"'")
    value = value.removeprefix("export ").removeprefix("CLOUDINARY_URL=").strip().strip("\"'")
    try:
        parsed = urlsplit(value)
        valid = parsed.scheme == "cloudinary" and parsed.hostname and parsed.username and parsed.password
    except ValueError:
        valid = False
    if not valid:
        raise RuntimeError("CLOUDINARY_URL biçimi geçersiz.")
    os.environ["CLOUDINARY_URL"] = value


def upload(video, day, hour):
    configure_cloudinary()
    import cloudinary
    import cloudinary.uploader
    try:
        result = cloudinary.uploader.upload(
            str(video), resource_type="video", public_id=f"english-robot-ai/{day}-{hour}", overwrite=True,
        )
        url = result["secure_url"]
        response = requests.head(url, timeout=(10, 30), allow_redirects=True)
        if not response.ok or not response.headers.get("Content-Type", "").startswith("video/"):
            raise RuntimeError("Cloudinary videosunun herkese açık video URL’si doğrulanamadı.")
    except (KeyError, requests.RequestException):
        raise RuntimeError("Cloudinary medya doğrulaması başarısız.") from None
    except cloudinary.exceptions.Error:
        # Serve the immutable repository asset from this project's Cloudinary account.
        if os.environ.get("GITHUB_REPOSITORY") != "englishrobotai-create/EnglishTeacher":
            raise RuntimeError("Cloudinary video yüklemesi başarısız.") from None
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        source = f"https://raw.githubusercontent.com/englishrobotai-create/EnglishTeacher/{revision}/{video.relative_to(ROOT)}"
        url = "https://res.cloudinary.com/fkcmxviy/video/fetch/" + source
        with requests.get(url, timeout=(10, 60)) as media:
            if (not media.ok or not media.headers.get("Content-Type", "").startswith("video/")
                    or media.content != video.read_bytes()):
                raise RuntimeError("Cloudinary dağıtım adresinde MP4 doğrulanamadı.") from None
        print("GitHub MP4 dosyası İngilizce projesinin Cloudinary dağıtım adresinde doğrulandı.")
    return url


def slot_time(day, hour):
    if hour == WEBCAM_HOUR:
        # One approved make-up slot. Preserve the original date and file IDs.
        if day == date(2026, 12, 28):
            return clock(19, 30)
        return clock(hour)
    if day >= date(2026, 12, 9):
        # Keep existing lesson file IDs while changing their publication times.
        return clock(13 if hour == 17 else hour)
    return clock(hour, 30 if day >= EVENING_SCHEDULE_START else 0)


def due_at(day, hour):
    return datetime.combine(day, slot_time(day, hour), ISTANBUL).astimezone(timezone.utc)


def parse_due(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def day_posts(service, organization, day, *, mode=None):
    channel_id = CHANNELS[service]
    start = datetime.combine(day, clock(0), ISTANBUL)
    filters = {
        "channelIds": [channel_id],
        "startDate": start.astimezone(timezone.utc).isoformat(),
        "endDate": (start + timedelta(days=1)).astimezone(timezone.utc).isoformat(),
    }
    after = None
    query = {"cover": COVER_POSTS, "status": STATUS_POSTS}.get(mode, POSTS)
    while True:
        data = buffer(query, {"input": {"organizationId": organization, "filter": filters}, "after": after})
        connection = data["posts"]
        for edge in connection["edges"]:
            post = edge["node"]
            due = parse_due(post.get("dueAt"))
            if due and due.astimezone(ISTANBUL).date() == day and post["status"] != "draft":
                yield post
        if not connection["pageInfo"]["hasNextPage"]:
            return
        after = connection["pageInfo"]["endCursor"]


def check_post(post, due, caption, verifying):
    state = post["status"]
    allowed = {"sent"} if verifying else {"buffer", "scheduled", "sent"}
    if (post["text"].strip() != caption.strip() or parse_due(post.get("dueAt")) != due
            or state not in allowed or post.get("schedulingType") != "automatic"
            or not post.get("assets")):
        raise RuntimeError(f"Mevcut Buffer kaydı doğrulanamadı ({state}). Yeni gönderi açılmadı.")
    return post["id"]


def lesson_source(post):
    assets = post.get("assets") or []
    return (assets[0].get("source") or "") if len(assets) == 1 else ""


def cover_metadata(hour, service, lesson):
    if hour not in (WEBCAM_HOUR, 20, 21) or service not in PROFILE_COVER_SERVICES:
        return {}
    offset = lesson.get("cover_offset_ms")
    return {} if offset is None else {"thumbnailOffset": offset}


def set_pending_cover(post, service, due, caption, metadata):
    if post["status"] not in {"buffer", "scheduled"}:
        raise RuntimeError("Kapak düzenlemek için gönderi Buffer kuyruğunda beklemeli.")
    if not metadata:
        raise RuntimeError("Bu derste doğrulanmış kapak karesi zamanı yok.")
    assets = post.get("assets") or []
    if len(assets) != 1 or not isinstance(assets[0].get("video"), dict):
        raise RuntimeError("Gönderinin video eki doğrulanamadı.")
    asset = assets[0]
    if asset["video"].get("thumbnailOffset") == metadata["thumbnailOffset"]:
        return post["id"]
    identity = {"id": asset["id"]} if asset.get("id") else {"url": asset["source"]}
    if asset["video"].get("title"):
        metadata = {**metadata, "title": asset["video"]["title"]}
    payload = {"id": post["id"], "assets": [{"video": {**identity, "metadata": metadata}}]}
    result = buffer(EDIT_COVER, {"input": payload})["editPost"]
    updated = result.get("post")
    if not updated:
        raise RuntimeError("Buffer kapak değişikliğini kabul etmedi: " + result.get("message", "Bilinmeyen neden."))
    post_id = check_post(updated, due, caption, False)
    updated_assets = updated["assets"]
    if (post_id != post["id"] or updated["channelId"] != CHANNELS[service]
            or updated["status"] not in {"buffer", "scheduled"} or len(updated_assets) != 1):
        raise RuntimeError("Kapak düzenlemesi sonrasında kuyruk kaydı doğrulanamadı.")
    fresh = updated_assets[0]
    if (fresh.get("source") != asset["source"] and not (asset.get("id") and fresh.get("id") == asset["id"])):
        raise RuntimeError("Kapak düzenlemesinden sonra video kaynağı eşleşmedi.")
    if (fresh.get("video") or {}).get("thumbnailOffset") != metadata["thumbnailOffset"]:
        raise RuntimeError("Kaydedilen kapak karesinin zamanı doğrulanamadı.")
    return post_id


def move_pending_post(post, service, due, lesson, video):
    if post["status"] not in {"buffer", "scheduled"} or post["schedulingType"] != "automatic":
        raise RuntimeError(f"Başka saatteki gönderinin durumu: {post['status']}.")
    source = lesson_source(post)
    address = urlsplit(source)
    media_host = address.netloc.lower()
    if address.scheme != "https" or not (
        media_host == "res.cloudinary.com" or media_host.endswith(".buffer.com")
        or (media_host == "raw.githubusercontent.com" and address.path.startswith("/englishrobotai-create/EnglishTeacher/"))
    ):
        raise RuntimeError("Taşınacak gönderinin video kaynağı doğrulanamadı.")
    # Confirm the original media before changing its slot. Send no Buffer credentials to the CDN.
    try:
        response = requests.get(source, stream=True, timeout=(8, 40), allow_redirects=False)
        with response, video.open("rb") as reference:
            if response.status_code != 200:
                raise RuntimeError("Taşınacak gönderinin videosu okunamadı.")
            for piece in response.iter_content(65536):
                if piece != reference.read(len(piece)):
                    raise RuntimeError("Başka saatteki videonun içeriği bu dersle eşleşmiyor.")
            if reference.read(1):
                raise RuntimeError("Başka saatteki video eksik.")
    except requests.RequestException:
        raise RuntimeError("Taşınacak gönderinin videosu okunamadı.") from None
    caption = lesson["captions"][service]
    payload = {"id": post["id"], "mode": "customScheduled", "dueAt": due.isoformat()}
    if post["text"].strip() != caption.strip():
        payload["text"] = caption
    result = buffer(MOVE_POST, {"input": payload})["editPost"]
    moved = result.get("post")
    if not moved:
        raise RuntimeError("Buffer saat değişikliğini kabul etmedi: " + result.get("message", "Bilinmeyen neden."))
    if (moved["id"] != post["id"] or moved["channelId"] != CHANNELS[service]
            or lesson_source(moved) != source):
        raise RuntimeError("Taşınan Buffer kaydının kanal, kimlik, medya veya başlık bilgisi eşleşmiyor.")
    return check_post(moved, due, caption, False)


def ab_media_hash(source):
    if urlsplit(source).scheme != "https":
        raise RuntimeError("A/B video adresi geçersiz.")
    try:
        with requests.get(source, timeout=(10, 45)) as response:
            response.raise_for_status()
            return hashlib.sha256(response.content).hexdigest()
    except requests.RequestException:
        raise RuntimeError("Buffer A/B video dosyası doğrulanamadı.") from None


def plan(day, hour, lesson, video, organizations, mode):
    if hour == 10 and not set(organizations) <= ab_services(day):
        raise ValueError("Bu tarihte A/B kartı için geçersiz kanal.")
    url = None
    errors = []
    for service, organization in organizations.items():
        if mode == "cover" and service not in PROFILE_COVER_SERVICES:
            continue
        try:
            due = due_at(day, hour)
            caption = lesson["captions"][service]
            metadata = cover_metadata(hour, service, lesson)
            day_records = list(day_posts(service, organization, day, mode=mode))
            records = [post for post in day_records if parse_due(post["dueAt"]) == due]
            if service == 'facebook' and day == date(2027,1,3) and hour == 10:
                if records: raise RuntimeError('Duplicate Buffer/Meta slot')
                from facebook_pilot import verify
                state = verify('1892947704956092', caption)
                print('Daily English Facebook Meta',state,'1892947704956092')
                if state not in ('SENT','SCHEDULED') or (mode=='verify' and state!='SENT'):
                    raise RuntimeError('Check existing Meta Reel. Do not repost.')
                continue
            if len(records) > 1:
                raise RuntimeError("Aynı saat için birden fazla Buffer gönderisi var.")
            elsewhere = [
                post for post in day_records if parse_due(post["dueAt"]) != due and (
                    (post.get("text") or "").strip() == caption.strip()
                    or Path(unquote(urlsplit(lesson_source(post)).path)).name == video.name
                )
            ]
            if hour == 21 and elsewhere:
                raise RuntimeError("Podcast başka saate planlanmış, tekrar gönderilmedi.")
            if hour in (10, WEBCAM_HOUR) and elsewhere:
                raise RuntimeError("Video başka bir saatte kayıtlı. Gönderi taşınmadı.")
            if hour == 20 and day >= QUIZ_START and elsewhere:
                raise RuntimeError("Test başka bir saatte kayıtlı. Gönderi taşınmadı.")
            if len(elsewhere) > 1 or (elsewhere and records):
                raise RuntimeError("Derse ait birden çok kayıt veya dolu hedef saat var.")
            if records:
                post_id = check_post(records[0], due, caption, mode == "verify")
                if hour == 10:
                    if ab_media_hash(lesson_source(records[0])) != lesson["sha256"]:
                        raise RuntimeError("A/B videosu uyuşmadı. Mevcut kayıt değiştirilmedi.")
                    print(f"{service} sesli A/B dosyası doğrulandı: {post_id} {lesson['sha256'][:12]}")
                if mode == "cover":
                    post_id = set_pending_cover(records[0], service, due, caption, metadata)
                    print(f"{service} kapak karesi: {metadata['thumbnailOffset']} ms")
                if mode == "status":
                    record = records[0]
                    link = urlsplit(record.get("externalLink") or "")._replace(query="", fragment="").geturl()
                    assets = record.get("assets") or []
                    offset = (assets[0].get("video") or {}).get("thumbnailOffset") if len(assets) == 1 else None
                    print(f"{service} {due.astimezone(ISTANBUL):%H:%M}: durum={record['status']} kapak={offset} bağlantı={link}")
            elif mode in {"cover", "verify", "status"}:
                raise RuntimeError("Yayın kaydı bulunamadı.")
            elif due < datetime.now(timezone.utc) + timedelta(minutes=5):
                raise RuntimeError("Yayın saati geçti veya beş dakikadan az kaldı.")
            elif elsewhere:
                post_id = move_pending_post(elsewhere[0], service, due, lesson, video)
            else:
                if url is None:
                    url = upload(video, day, hour)
                asset = {"url": url}
                if metadata:
                    asset["metadata"] = metadata
                payload = {
                    "channelId": CHANNELS[service], "text": caption,
                    "assets": [{"video": asset}],
                    "schedulingType": "automatic", "mode": "customScheduled",
                    "dueAt": due.isoformat(),
                }
                if service == "instagram":
                    payload["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
                elif service == "facebook":
                    payload["metadata"] = {"facebook": {"type": "reel"}}
                result = buffer(MUTATION, {"input": payload})["createPost"]
                if "post" not in result:
                    raise RuntimeError("Buffer gönderiyi kabul etmedi: " + result.get("message", "Bilinmeyen neden."))
                post_id = check_post(result["post"], due, caption, False)
            print(f"{service}: {post_id} · {due.astimezone(ISTANBUL):%d.%m.%Y %H:%M}")
        except (RuntimeError, ValueError) as error:
            errors.append(f"{service}: {error}")
    if errors:
        raise RuntimeError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("validate", "preflight", "publish", "verify", "cover", "status"))
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--hour", type=int, choices=(10, 15, WEBCAM_HOUR, 17, 19, 20, 21))
    args = parser.parse_args()
    if args.mode == "cover" and (args.hour != WEBCAM_HOUR or args.date is None):
        parser.error("Kapak düzenlemesi için tarih ve 16.00 saati gerekli.")
    today = datetime.now(ISTANBUL).date()
    day = args.date or today
    if args.mode == "preflight":
        verified_channels()
        configure_cloudinary()
        import cloudinary.api
        try:
            response = cloudinary.api.ping()
        except Exception:
            raise RuntimeError("Cloudinary bağlantısı doğrulanamadı.") from None
        if response.get("status") != "ok":
            raise RuntimeError("Cloudinary bağlantısı doğrulanamadı.")
        print("Buffer kanalları ve Cloudinary bağlantısı doğrulandı.")
        return
    day_hours = PUBLISH_HOURS
    if day < EVENING_SCHEDULE_START:
        day_hours = (15, 17, 19) if day >= NEW_SCHEDULE_START else (19, 20)
    webcam_lesson = ROOT / "webcam-lessons" / f"{day}-{WEBCAM_HOUR}.json"
    if args.hour == WEBCAM_HOUR or (args.mode in {"verify", "status"} and webcam_lesson.is_file()):
        day_hours = (*day_hours, WEBCAM_HOUR)
    if day >= QUIZ_START and args.hour == 20:
        day_hours = (*day_hours, 20)
    if args.hour == 10 and day >= AB_START:
        day_hours = (10,)
        if args.mode == "publish" and day not in (today, today + timedelta(days=1)):
            parser.error("A/B kartı yalnızca bugün veya yarın için planlanabilir.")
    if args.hour == 21:
        day_hours = (21,)
    if args.hour and args.hour not in day_hours:
        parser.error("Seçilen saat bu tarihin yayın planında yok.")
    hours = (args.hour,) if args.hour else day_hours
    organizations = verified_channels(log_profiles=args.mode in {"cover", "status"}, partial=True) if args.mode != "validate" else {}
    if day < FACEBOOK_START:
        organizations.pop("facebook", None)
        if args.mode == "publish":
            raise RuntimeError("Geçişten önceki gün için yeni gönderi oluşturulamaz.")
    expected = set(CHANNELS) if day >= FACEBOOK_START else {"instagram", "tiktok"}
    if args.hour == 10:
        expected = ab_services(day)
        organizations = {k: v for k, v in organizations.items() if k in expected}
    if args.mode == "cover":
        expected = PROFILE_COVER_SERVICES
    errors = []
    if args.mode != "validate":
        for service in sorted(expected - organizations.keys()):
            errors.append(f"{service}: Buffer bağlantısı doğrulanamadı.")
    lessons = {}
    for hour in hours:
        try:
            lessons[hour] = load_lesson(day, hour)
        except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
            errors.append(f"{day} {slot_time(day, hour):%H:%M}: {error}")
    phrases = [" ".join(lesson["phrase"].casefold().split()).strip(".!?") for lesson, _ in lessons.values()]
    if len(set(phrases)) != len(phrases):
        raise RuntimeError(f"{day}: Günün derslerinin İngilizce ifadeleri farklı olmalı.")
    for hour, (lesson, video) in lessons.items():
        try:
            if args.mode == "validate":
                print(f"{day} {slot_time(day, hour):%H:%M} dersi ve video doğrulandı.")
            else:
                plan(day, hour, lesson, video, organizations, args.mode)
        except (OSError, ValueError, RuntimeError) as error:
            errors.append(f"{day} {slot_time(day, hour):%H:%M}: {error}")
    if errors:
        raise RuntimeError("\n".join(errors))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError) as error:
        raise SystemExit(str(error)) from None