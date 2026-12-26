from httpx2 import Client

from config import settings

BEST_MATCHES = 10  # YouTube's best matches for the lesson; we sort only these by views
TOP = 3

client = Client(
    base_url="https://www.googleapis.com/youtube/v3/",
    headers={"X-Goog-Api-Key": settings.youtube_api_key.get_secret_value()},
    timeout=20,
)


def top_videos(words: str, language: str) -> list[tuple[str, str]]:
    """The id and title of the best matches in this language, most views first."""
    found = get(
        "search",
        part="snippet",
        type="video",
        q=words,
        maxResults=BEST_MATCHES,
        relevanceLanguage=language,
        videoDuration="medium",  # 4 to 20 minutes
        videoEmbeddable="true",  # can play on our page
        safeSearch="strict",
    )
    if not found:
        return []
    videos = get("videos", part="snippet,statistics", id=",".join(video["id"]["videoId"] for video in found))
    videos = [video for video in videos if may_speak(video, language)]
    videos.sort(key=lambda video: int(video["statistics"].get("viewCount", 0)), reverse=True)
    return [(video["id"], video["snippet"]["title"]) for video in videos[:TOP]]


def may_speak(video: dict, language: str) -> bool:
    """YouTube does not know the language of every video. Those stay, and our AI checks them."""
    return video["snippet"].get("defaultAudioLanguage", language).split("-")[0] == language


def get(address: str, **question: str | int) -> list[dict]:
    return client.get(address, params=question).raise_for_status().json()["items"]
