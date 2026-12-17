"""Remove only EnglishRobotAI video copies with complete Buffer publication evidence."""
import os
import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from publish_lessons import CHANNELS, FACEBOOK_START, ISTANBUL, buffer, configure_cloudinary, verified_channels

POSTS = """
query RetentionPosts($input: PostsInput!, $after: String) {
  posts(input: $input, first: 100, after: $after) {
    edges { node { id channelId status sentAt assets { source } } }
    pageInfo { hasNextPage endCursor }
  }
}
"""
LESSON_ID = re.compile(r"english-robot-ai/\d{4}-\d{2}-\d{2}-(15|16|17|19|20|21)")


def channel_evidence(organizations):
    by_source = defaultdict(list)
    for org in set(organizations.values()):
        channels = [CHANNELS[s] for s, owner in organizations.items() if owner == org]
        inputs = {"organizationId": org, "filter": {"channelIds": channels}}
        cursor = None
        while True:
            page = buffer(POSTS, {"input": inputs, "after": cursor})["posts"]
            for edge in page["edges"]:
                post = edge["node"]
                if post["channelId"] in channels:
                    for asset in post.get("assets") or []:
                        by_source[asset.get("source")].append(post)
            if not page["pageInfo"]["hasNextPage"]:
                break
            cursor = page["pageInfo"]["endCursor"]
            if not cursor:
                raise RuntimeError("Buffer pagination incomplete")
    return by_source


def last_publication(posts):
    channels = set()
    times = []
    for post in posts:
        if post["status"] != "sent" or not post.get("sentAt"):
            return None
        stamp = datetime.fromisoformat(post["sentAt"].replace("Z", "+00:00"))
        if stamp.utcoffset() is None:
            return None
        channels.add(post["channelId"])
        times.append(stamp)
    return max(times) if channels == set(CHANNELS.values()) else None


def main():
    today = datetime.now(ISTANBUL).date()
    morning = datetime.combine(today, time(6), ISTANBUL).astimezone(timezone.utc)
    if datetime.now(timezone.utc) < morning:
        return
    cutoff = morning - timedelta(days=5)
    configure_cloudinary()
    import cloudinary.api
    import cloudinary.uploader

    evidence = channel_evidence(verified_channels())
    cursor = None
    candidates = []
    while True:
        page = cloudinary.api.resources(resource_type="video", type="upload",
                                        prefix="english-robot-ai/", max_results=500,
                                        next_cursor=cursor)
        for asset in page["resources"]:
            if LESSON_ID.fullmatch(asset["public_id"]):
                candidates.append(asset)
        cursor = page.get("next_cursor")
        if not cursor:
            break
    for asset in candidates:
        key = asset["public_id"]
        latest = last_publication(evidence.get(asset["secure_url"], []))
        if latest is None or latest > cutoff:
            print(f"Keep {key}: missing confirmation or retention period still active")
            continue
        day_text, hour_text = key.rsplit("/", 1)[1].rsplit("-", 1)
        day, hour = date.fromisoformat(day_text), int(hour_text)
        if day < FACEBOOK_START:
            print(f"Keep {key}: historical YouTube publication used the former Buffer channel")
            continue
        if hour in (16, 19):
            if not os.environ.get("YOUTUBE_PILOT_OAUTH"):
                print(f"Keep {key}: YouTube publication cannot be verified")
                continue
            try:
                from youtube_lessons import public_time
                if public_time(day, hour) > cutoff:
                    continue
            except Exception:
                print(f"Keep {key}: missing YouTube publication evidence")
                continue
        current = cloudinary.api.resource(key, resource_type="video", type="upload")
        if any(current[k] != asset[k] for k in ("asset_id", "version", "secure_url")):
            print(f"Keep {key}: asset changed")
            continue
        result = cloudinary.uploader.destroy(key, resource_type="video", type="upload", invalidate=True)
        if result.get("result") != "ok":
            raise RuntimeError(f"Deletion not confirmed for {key}")
        print(f"Deleted Cloudinary video {key}; last confirmed publication {latest.isoformat()}")


if __name__ == "__main__":
    main()
