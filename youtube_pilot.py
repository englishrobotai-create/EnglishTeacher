"""Authorize and test EnglishRobotAI uploads without changing Buffer."""
import argparse
from datetime import date
import json
import os
from pathlib import Path
import re
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

SCOPES = (
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
)
EXPECTED_CHANNEL = "UCn59OQGyIixTod-kPc1OEkA"
TOKEN_URI = "https://oauth2.googleapis.com/token"
ROOT = Path(__file__).resolve().parent


def channel_info(api, expected):
    if expected != EXPECTED_CHANNEL:
        raise ValueError("Select the YouTube channel linked by the English Teacher project site.")
    items = api.channels().list(part="snippet,contentDetails", mine=True, maxResults=2).execute().get("items", [])
    if len(items) != 1 or items[0]["id"] != expected:
        raise ValueError("The authorized YouTube channel is not the expected channel. No upload made.")
    return items[0]


def verify_channel(api, expected):
    return channel_info(api, expected)["snippet"]["title"]


def authorize(args):
    target = args.output.expanduser().resolve()
    if target.is_relative_to(ROOT) or target.exists():
        raise ValueError("Select a new output file outside the repository.")
    flow = InstalledAppFlow.from_client_secrets_file(str(args.client_json), SCOPES)
    credentials = flow.run_local_server(host="127.0.0.1", port=0, access_type="offline", prompt="consent",
                                        authorization_prompt_message="")
    if not credentials.refresh_token:
        raise ValueError("Google did not grant offline access. No secret written.")
    with build("youtube", "v3", credentials=credentials, cache_discovery=False) as api:
        verify_channel(api, args.channel_id)
    payload = dict(client_id=credentials.client_id, client_secret=credentials.client_secret,
                   refresh_token=credentials.refresh_token, channel_id=args.channel_id, token_uri=TOKEN_URI)
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    print("Channel verified. Copy the local JSON contents to the GitHub Actions secret YOUTUBE_PILOT_OAUTH.")


def media_path(day, hour):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise ValueError("Lesson date must be YYYY-MM-DD.")
    date.fromisoformat(day)
    if hour not in (17, 19):
        raise ValueError("Lesson hour must be 17 or 19.")
    path = ROOT / "lessons" / f"{day}-{hour}.mp4"
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError("The chosen lesson MP4 is missing from the checked-out repository.")
    return path


def upload_private(api, expected, path):
    channel = channel_info(api, expected)
    playlist = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    cursor = None
    while True:
        page = api.playlistItems().list(part="snippet,contentDetails", playlistId=playlist,
                                       maxResults=50, pageToken=cursor).execute(num_retries=2)
        for item in page.get("items", []):
            if item["snippet"]["title"] != "EnglishRobotAI | Private connection test":
                continue
            existing = api.videos().list(part="snippet,status", id=item["contentDetails"]["videoId"]).execute().get("items", [])
            if len(existing) != 1:
                raise ValueError("Previous test found but could not be verified. Check Studio.")
            video = existing[0]
            if (video["snippet"]["channelId"] != expected or video["status"]["privacyStatus"] != "private"
                    or video["status"].get("uploadStatus") not in ("uploaded", "processed")):
                raise ValueError("Previous test found with unexpected visibility or processing status. Check Studio.")
            print(f"Existing private test verified: {video['id']}")
            return
        cursor = page.get("nextPageToken")
        if not cursor:
            break
    body = {
        "snippet": {"title": "EnglishRobotAI | Private connection test", "categoryId": "27",
                    "description": "Private upload test. Not part of the scheduled lessons."},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False},
    }
    response = api.videos().insert(
        part="snippet,status", body=body, notifySubscribers=False,
        media_body=MediaFileUpload(str(path), mimetype="video/mp4", chunksize=4*1024*1024, resumable=True),
    ).execute(num_retries=0)
    video_id = response["id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("Upload returned an invalid video ID. Inspect Studio before retrying.")
    print(f"Private test upload ID: {video_id}. Do not rerun before inspecting Studio.")
    videos = api.videos().list(part="snippet,status", id=video_id).execute(num_retries=2).get("items", [])
    if len(videos) != 1 or videos[0]["snippet"]["channelId"] != expected or videos[0]["status"]["privacyStatus"] != "private":
        raise ValueError("Could not verify channel and privacy. Inspect Studio before retrying.")
    state = videos[0]["status"]["uploadStatus"]
    if state not in ("uploaded", "processed"):
        raise ValueError("YouTube has not accepted the video. Inspect Studio before retrying.")
    print(f"Correct channel and private visibility verified. YouTube upload status: {state}.")


def channel_credentials():
    if not os.environ.get("YOUTUBE_PILOT_OAUTH"):
        raise ValueError("GitHub Actions secret YOUTUBE_PILOT_OAUTH is missing.")
    config = json.loads(os.environ.get("YOUTUBE_PILOT_OAUTH", "{}"))
    credentials = Credentials(token=None, token_uri=TOKEN_URI, refresh_token=config["refresh_token"],
                              client_id=config["client_id"], client_secret=config["client_secret"], scopes=SCOPES)
    credentials.refresh(Request())
    return credentials, config["channel_id"]


def pilot(args):
    path = media_path(args.date, args.hour)
    credentials, channel_id = channel_credentials()
    with build("youtube", "v3", credentials=credentials, cache_discovery=False) as api:
        upload_private(api, channel_id, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    auth = sub.add_parser("authorize")
    auth.add_argument("--client-json", type=Path, required=True)
    auth.add_argument("--channel-id", default=EXPECTED_CHANNEL)
    auth.add_argument("--output", type=Path, required=True)
    test = sub.add_parser("private-test")
    test.add_argument("--date", required=True)
    test.add_argument("--hour", type=int, required=True)
    args = parser.parse_args()
    try:
        (authorize if args.mode == "authorize" else pilot)(args)
    except HttpError as exc:
        print(f"YouTube API returned HTTP {exc.resp.status}. Check YouTube Studio before any retry.", file=sys.stderr)
        return 1
    except Exception:
        # Do not print exception details from credentials, OAuth, or HTTP clients in Actions.
        print("Pilot stopped. Check the lesson date, OAuth settings and expected channel; if an upload might have begun, inspect Studio before retrying.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
