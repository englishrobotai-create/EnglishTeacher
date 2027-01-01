"""Schedule and verify the 10.00, 13.00, 16.00, 19.00, 20.00 and 21.00 English Teacher Shorts on YouTube."""
import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import os
import sys
import time

from google.auth.exceptions import GoogleAuthError
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from publish_lessons import FACEBOOK_START, ISTANBUL, due_at, load_lesson, parse_due
from youtube_pilot import channel_credentials, channel_info


def find_lesson(api, channel, day, hour, title):
    marker = f"englishteacher-{day}-{hour}"
    playlist = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    token = None
    matches = []
    while True:
        page = api.playlistItems().list(
            part="contentDetails", playlistId=playlist, maxResults=50, pageToken=token,
        ).execute(num_retries=2)
        ids = [item["contentDetails"]["videoId"] for item in page.get("items", [])]
        if ids:
            items = api.videos().list(part="snippet,status", id=",".join(ids)).execute(num_retries=2)
            for video in items.get("items", []):
                snippet = video["snippet"]
                if snippet["channelId"] != channel["id"]:
                    continue
                if day == date(2026, 12, 28) and hour == 10 and video["id"] == "BD_gKuV-6C0":
                    old = "sha256-4c11b56a940deb3ac744255ad3e96bcde3db3c028fc0263df8278543ed565218"
                    if (video["status"]["privacyStatus"] != "private" or video["status"].get("publishAt")
                            or old not in snippet.get("tags", []) or marker not in snippet.get("tags", [])):
                        raise ValueError("Eski sessiz videonun yayından kaldırıldığı doğrulanamadı.")
                    continue
                if marker in snippet.get("tags", []):
                    matches.append(video)
                elif hour in (10, 13, 16, 21) and any(
                    stamp and parse_due(stamp) == due_at(day, hour)
                    for stamp in (video["status"].get("publishAt"), snippet.get("publishedAt"))
                ):
                    raise ValueError(f"{hour}.00 için başka bir video var. Yeniden yükleme yapılmadı.")
                elif snippet["title"].strip() == title.strip():
                    stamps = [video["status"].get("publishAt"), snippet.get("publishedAt")]
                    if any(s and parse_due(s).astimezone(ISTANBUL).date() == day for s in stamps):
                        raise ValueError("Aynı başlıklı video bu tarihte kanalda zaten var. Studio'da kontrol edin.")
        token = page.get("nextPageToken")
        if not token:
            break
    if len(matches) > 1:
        raise ValueError("Derse ait birden fazla YouTube videosu bulundu.")
    return matches[0] if matches else None


def check_video(video, channel, lesson, digest, day, hour, require_public):
    snippet, status = video["snippet"], video["status"]
    if (snippet["channelId"] != channel["id"] or snippet["title"] != lesson["youtube_title"]
            or snippet.get("description", "") != lesson["captions"]["youtube"]
            or digest not in snippet.get("tags", []) or status.get("uploadStatus") not in {"uploaded", "processed"}):
        raise ValueError("YouTube kanal, dosya, başlık, açıklama veya işleme durumu eşleşmedi.")
    due = due_at(day, hour)
    if status["privacyStatus"] == "public" and status.get("uploadStatus") == "processed":
        if parse_due(snippet["publishedAt"]).astimezone(ISTANBUL).date() != day:
            raise ValueError("YouTube yayın tarihi dersle eşleşmiyor.")
        return "yayımlandı"
    if require_public or status["privacyStatus"] != "private" or parse_due(status.get("publishAt")) != due:
        raise ValueError("YouTube'da beklenen görünürlük veya yayın saati doğrulanamadı.")
    return "planlandı"


def confirm_upload(api, video_id, channel, lesson, digest, day, hour):
    # YouTube can return the ID before the new video's metadata is readable.
    # Retry only the read for that ID, never the insert.
    reason = "YouTube video bilgileri henüz tamamlanmadı."
    for delay in (0, 5, 15, 30, 60):
        if delay:
            time.sleep(delay)
        result = api.videos().list(part="snippet,status", id=video_id).execute(num_retries=2)
        items = result.get("items", [])
        if not items:
            continue
        if len(items) != 1 or items[0].get("id") != video_id:
            raise ValueError("YouTube beklenen video kimliğini döndürmedi.")
        video = items[0]
        if video.get("status", {}).get("uploadStatus") in {"failed", "rejected", "deleted"}:
            raise ValueError("YouTube videoyu işleyemedi, reddetti veya kaldırdı.")
        try:
            state = check_video(video, channel, lesson, digest, day, hour, require_public=False)
        except KeyError:
            continue
        except ValueError as error:
            reason = str(error)
            continue
        return video, state
    raise ValueError(f"{reason} Mevcut yüklemeyi YouTube Studio'da kontrol edin.")


def output(name, value):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
            print(f"{name}={value}", file=handle)


def process(api, channel, day, hour, mode):
    if hour == 10 and mode in {"inspect", "upload"} and (day - datetime.now(ISTANBUL).date()).days not in (0, 1):
        raise ValueError("A/B kartı yalnızca bugün veya yarın için planlanabilir.")
    # Vocabulary files retain their legacy -17 suffix. Scheduling uses 13:00 Istanbul.
    lesson, path = load_lesson(day, 17 if hour == 13 else hour)
    digest = "sha256-" + hashlib.sha256(path.read_bytes()).hexdigest()
    video = find_lesson(api, channel, day, hour, lesson["youtube_title"])
    if video is None:
        if mode == "verify":
            raise ValueError("YouTube kanalında bu ders bulunamadı.")
        if due_at(day, hour) <= datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("Yayın saati geçti veya beş dakikadan az kaldı.")
        if mode == "inspect":
            output("upload", "yes")
            return
        if mode != "upload" or os.environ.get("SLOT_RESERVED") != f"{day}-{hour}":
            raise ValueError("YouTube yüklemesi için ders kaydı bulunamadı.")
        body = {
            "snippet": {"title": lesson["youtube_title"], "description": lesson["captions"]["youtube"],
                        "categoryId": "27", "tags": [f"englishteacher-{day}-{hour}", digest]},
            "status": {"privacyStatus": "private", "publishAt": due_at(day, hour).isoformat(),
                       "selfDeclaredMadeForKids": False},
        }
        result = api.videos().insert(
            part="snippet,status", body=body, notifySubscribers=False,
            media_body=MediaFileUpload(str(path), mimetype="video/mp4", resumable=True),
        ).execute(num_retries=0)
        print("YouTube yükleme kimliği:", result["id"], flush=True)
        video, state = confirm_upload(api, result["id"], channel, lesson, digest, day, hour)
    else:
        state = check_video(video, channel, lesson, digest, day, hour, mode == "verify")
    print(f"YouTube {day} {hour}.00 {state}: https://www.youtube.com/shorts/{video['id']}", flush=True)
    return parse_due(video["snippet"]["publishedAt"]) if state == "yayımlandı" else None


def public_time(day, hour):
    credentials, expected = channel_credentials()
    with build("youtube", "v3", credentials=credentials, cache_discovery=False) as api:
        return process(api, channel_info(api, expected), day, hour, "verify")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("check", "inspect", "upload", "verify"))
    parser.add_argument("--date", type=date.fromisoformat)
    parser.add_argument("--hour", type=int, choices=(10, 13, 16, 19, 20, 21))
    args = parser.parse_args()
    if args.mode != "check" and (not args.date or args.date < FACEBOOK_START or not args.hour):
        parser.error("Yeni yayın düzenine ait bir tarih ile 10, 13, 16, 19, 20 ya da 21 saatini seçin.")
    credentials, expected = channel_credentials()
    with build("youtube", "v3", credentials=credentials, cache_discovery=False) as api:
        channel = channel_info(api, expected)
        print(f"YouTube kanalı doğrulandı: {channel['snippet']['title']} ({channel['id']})")
        if args.mode != "check":
            process(api, channel, args.date, args.hour, args.mode)


if __name__ == "__main__":
    try:
        main()
    except GoogleAuthError:
        sys.exit("Google, YouTube kanal yetkisini kabul etmedi. Bağlantıyı yenileyin.")
    except HttpError as exc:
        sys.exit(f"YouTube API HTTP {exc.resp.status}. Tekrar yüklemeden önce Studio'yu kontrol edin.")
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        # Known application errors contain no credentials. Do not log authentication payloads.
        sys.exit(str(exc) if isinstance(exc, (ValueError, RuntimeError)) and not isinstance(exc, UnicodeError)
                 else "Ders dosyası veya YouTube yetkilendirme kaydı okunamadı.")
