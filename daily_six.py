"""Read-only audit of six EnglishRobotAI slots, using the same IDs as the publishers."""
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path
import json
import os
import publish_lessons as p

# Public time, directory, file suffix, lesson
PLAN = (
    (10, "morning-ab", 10, "Sesli A/B"),
    (13, "lessons", 17, "Günün 5 kelimesi"),
    (16, "webcam-lessons", 16, "Öğretmen"),
    (19, "lessons", 19, "Günün ifadesi"),
    (20, "quiz-lessons", 20, "Mini test"),
    (21, "podcast-lessons", 21, "Slow English"),
)
CHANNEL = "UCn59OQGyIixTod-kPc1OEkA"
SERVICES = ("instagram", "facebook", "tiktok", "youtube")

def load(day, folder, suffix):
    stem = p.ROOT / folder / f"{day}-{suffix}"
    if not all(stem.with_suffix(ext).is_file() for ext in (".json", ".mp4")):
        return None
    lesson = json.loads(stem.with_suffix(".json").read_bytes())
    if suffix == 10:
        lesson = p.ab_captions(day, lesson)
    return lesson, "sha256-" + sha256(stem.with_suffix(".mp4").read_bytes()).hexdigest()

def youtube():
    import youtube_lessons as y
    credentials, expected = y.channel_credentials()
    api = y.build("youtube", "v3", credentials=credentials, cache_discovery=False)
    ch = y.channel_info(api, expected)
    if ch["id"] != CHANNEL:
        raise ValueError("Wrong channel")
    ids = [i["contentDetails"]["videoId"] for i in api.playlistItems().list(
        part="contentDetails", playlistId=ch["contentDetails"]["relatedPlaylists"]["uploads"],
        maxResults=50).execute(num_retries=2)["items"]]
    return api.videos().list(part="snippet,status", id=",".join(ids)).execute(num_retries=2)["items"] if ids else []

def check(service, records, day, hour, source, now):
    due = p.due_at(day, hour)
    late = now >= due + timedelta(minutes=10)
    if records is None:
        return "UNAVAILABLE"
    if service == "youtube":
        tag = f"englishteacher-{day}-{hour}"
        hits = [v for v in records if tag in v["snippet"].get("tags", []) or
                p.parse_due(v["status"].get("publishAt") or v["snippet"].get("publishedAt")) == due]
    else:
        hits = [v for v in records if p.parse_due(v.get("dueAt")) == due]
    if len(hits) > 1:
        return "DUPLICATE"
    if not source:
        return "NO_MEDIA" if not hits else "UNVERIFIED"
    if service=='facebook' and str(day)=='2027-01-03' and hour==10:
        if hits:return 'DUPLICATE'
        from facebook_pilot import verify
        state=verify('1892947704956092',source[0]['captions'][service])
        return 'META_SENT' if state=='SENT' else state
    if not hits:
        return "MISSING"
    lesson, digest = source
    item = hits[0]
    if service == "youtube":
        sn, st = item["snippet"], item["status"]
        if (sn["channelId"] != CHANNEL or tag not in sn.get("tags", []) or digest not in sn.get("tags", [])
            or sn["title"] != lesson["youtube_title"] or sn.get("description","") != lesson["captions"]["youtube"]
            or st.get("uploadStatus") not in ("processed","uploaded")):
            return "MISMATCH"
        if st["privacyStatus"] == "public" and st["uploadStatus"] == "processed":
            if abs((p.parse_due(sn["publishedAt"])-due).total_seconds())>600:
                return "WRONG_TIME"
            return "PUBLIC"
        if st["privacyStatus"] != "private" or p.parse_due(st.get("publishAt")) != due:
            return "MISMATCH"
    else:
        try:
            p.check_post(item, due, lesson["captions"][service], False)
        except RuntimeError:
            return "MISMATCH"
        if item["status"] == "sent":
            return "SENT"
    return "OVERDUE" if late else "SCHEDULED"

def main():
    now = datetime.now(p.ISTANBUL)
    day = now.date()
    if os.getenv("SIX_CRON") == "40 18 * * *" and now.hour < 10:
        day -= timedelta(days=1)
    records = {}
    try:
        channels = p.verified_channels(partial=True)
    except Exception as exc:
        print("Buffer", type(exc).__name__)
        channels = {}
    for service, org in channels.items():
        try:
            records[service] = list(p.day_posts(service, org, day))
        except Exception as exc:
            print(service, type(exc).__name__)
    try:
        records["youtube"] = youtube()
    except Exception as exc:
        print("YouTube", type(exc).__name__)
    lines = [f"## Daily English · {day} · {now:%H:%M} TSİ",
             "|Saat|Ders|Instagram|Facebook|TikTok|YouTube|","|---|---|---|---|---|---|"]
    ok = 0
    for h, folder, suffix, topic in PLAN:
        try:
            source = load(day,folder,suffix)
        except Exception:
            source = None
        states = []
        for service in SERVICES:
            try:
                result = check(service,records.get(service),day,h,source,now)
            except Exception as exc:
                result = "ERROR"
                print(h,service,type(exc).__name__)
            states.append(result)
            ok += result in ("PUBLIC","SENT","SCHEDULED","META_SENT")
        lines.append(f"|{h}.00|{topic}|"+"|".join(states)+"|")
    lines.append(f"\nDoğrulanan kayıt sayısı {ok}/24. SCHEDULED planı, META_SENT doğrudan Facebook, SENT Buffer gönderimini, PUBLIC herkese açık YouTube videosunu gösterir.")
    report = "\n".join(lines)
    print(report)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf8") as f:
            print(report,file=f)
    if ok < 24:
        print("::warning::Eksik veya doğrulanamayan kayıtlar var. Yeniden gönderim yapılmadı.")

if __name__=="__main__":
    main()