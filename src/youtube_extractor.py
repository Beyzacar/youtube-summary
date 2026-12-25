"""YouTube video metadata and transcript extraction utilities."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional
from urllib.parse import parse_qs, urlparse

import requests
from youtube_transcript_api import YouTubeTranscriptApi


@dataclass
class VideoData:
    """Extracted YouTube video metadata and transcript."""

    video_id: str
    url: str
    title: str
    author: str
    transcript_text: str
    language: str


def extract_video_id(url: str) -> str:
    """Extract the 11-character YouTube video ID from standard, short, or embed URLs."""
    url = url.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url

    parsed = urlparse(url)
    host = parsed.netloc.lower()

    if "youtu.be" in host:
        vid = parsed.path.lstrip("/").split("/")[0]
        if vid:
            return vid

    if "youtube.com" in host or "youtube-nocookie.com" in host:
        if parsed.path == "/watch":
            qs = parse_qs(parsed.query)
            if "v" in qs and qs["v"]:
                return qs["v"][0]
        for prefix in ("/shorts/", "/embed/", "/live/", "/v/"):
            if parsed.path.startswith(prefix):
                vid = parsed.path[len(prefix) :].split("/")[0]
                if vid:
                    return vid

    raise ValueError("Geçerli bir YouTube video bağlantısı veya ID'si girin.")


def fetch_video_metadata(url: str, video_id: str) -> tuple[str, str]:
    """Fetch video title and channel name via YouTube oEmbed endpoint."""
    oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
    try:
        resp = requests.get(oembed_url, timeout=10)
        if resp.ok:
            data = resp.json()
            return (
                data.get("title") or f"YouTube Video ({video_id})",
                data.get("author_name") or "Bilinmeyen Kanal",
            )
    except requests.RequestException:
        pass
    return f"YouTube Video ({video_id})", "Bilinmeyen Kanal"


def _format_timestamp(seconds: float) -> str:
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def fetch_transcript(video_id: str, preferred_languages: Optional[List[str]] = None) -> tuple[str, str]:
    """Fetch transcript text with timestamps using youtube-transcript-api."""
    if preferred_languages is None:
        preferred_languages = ["tr", "en", "de", "fr", "es"]

    api = YouTubeTranscriptApi()
    transcript_list = api.list(video_id)

    chosen = None
    try:
        chosen = transcript_list.find_transcript(preferred_languages)
    except Exception:
        # Fallback to the first available transcript
        for t in transcript_list:
            chosen = t
            break

    if chosen is None:
        raise RuntimeError("Bu video için altyazı/transkript bulunamadı.")

    fetched = chosen.fetch()
    lines = []
    for snippet in fetched:
        start = getattr(snippet, "start", None)
        text = getattr(snippet, "text", None)
        if start is None and isinstance(snippet, dict):
            start = snippet.get("start", 0.0)
            text = snippet.get("text", "")
        clean_text = " ".join(str(text or "").split())
        if clean_text:
            lines.append(f"[{_format_timestamp(float(start or 0.0))}] {clean_text}")

    if not lines:
        raise RuntimeError("Transkript boş döndü.")

    lang_code = getattr(chosen, "language_code", "unknown")
    return "\n".join(lines), lang_code


def extract_youtube_video(url: str, preferred_languages: Optional[List[str]] = None) -> VideoData:
    """Extract metadata and transcript for a YouTube URL."""
    video_id = extract_video_id(url)
    canonical_url = f"https://www.youtube.com/watch?v={video_id}"
    title, author = fetch_video_metadata(canonical_url, video_id)
    transcript_text, language = fetch_transcript(video_id, preferred_languages)
    return VideoData(
        video_id=video_id,
        url=canonical_url,
        title=title,
        author=author,
        transcript_text=transcript_text,
        language=language,
    )
