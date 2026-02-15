"""
Video Info Tool - YouTube video bilgisi çeken araç
===================================================
YouTube oEmbed API kullanarak video başlığı, kanal adı,
thumbnail gibi meta bilgileri getirir.

get_video_duration: Transcript metadata'sından video süresini hesaplar.
Agent bu bilgiyle "kısa video mı, uzun video mu?" stratejisi belirler.

Ek API key gerektirmez.
"""

import re
import urllib.request
import json

from youtube_transcript_api import YouTubeTranscriptApi


def extract_video_id(url: str) -> str:
    """YouTube URL'sinden video ID'sini çıkar."""
    patterns = [
        r'(?:v=|/v/|youtu\.be/|/embed/)([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    raise ValueError(f"Geçerli bir YouTube URL'si değil: {url}")


async def get_video_info(input_data: dict) -> dict:
    """
    YouTube videosunun meta bilgilerini getirir.

    oEmbed API üzerinden:
    - Video başlığı
    - Kanal adı
    - Thumbnail URL
    """
    url = input_data.get("url")
    if not url:
        raise ValueError("URL gerekli")

    video_id = extract_video_id(url)
    oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"

    req = urllib.request.Request(oembed_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())

    return {
        "video_id": video_id,
        "title": data.get("title", "Bilinmiyor"),
        "author": data.get("author_name", "Bilinmiyor"),
        "author_url": data.get("author_url", ""),
        "thumbnail_url": data.get("thumbnail_url", ""),
    }


async def get_video_duration(input_data: dict) -> dict:
    """
    Video süresini ve transcript istatistiklerini döndürür.

    Agent bu tool'u çağırarak videonun ne kadar uzun olduğunu öğrenir
    ve buna göre strateji belirler:
    - Kısa video (< 10 dk) → tüm transcript'i çek
    - Orta video (10-30 dk) → chunk'lar halinde çek
    - Uzun video (> 30 dk) → sadece ilk 10 dk + son 5 dk
    """
    url = input_data.get("url")
    if not url:
        raise ValueError("URL gerekli")

    video_id = extract_video_id(url)
    api = YouTubeTranscriptApi()

    transcript_list = api.list(video_id)

    language = None
    for t in transcript_list:
        if t.language_code == "tr":
            language = "tr"
            break
    if language is None:
        for t in transcript_list:
            if t.language_code == "en":
                language = "en"
                break
    if language is None:
        for t in transcript_list:
            language = t.language_code
            break

    if language is None:
        raise ValueError("Bu video için transkript bulunamadı")

    fetched = api.fetch(video_id, languages=[language])
    snippets = list(fetched)

    if not snippets:
        return {"error": "Transcript boş"}

    last = snippets[-1]
    total_seconds = int(last.start + last.duration)
    total_minutes = total_seconds / 60
    word_count = sum(len(s.text.split()) for s in snippets)

    # Token tahmini (ortalama 1 kelime ≈ 1.3 token)
    estimated_tokens = int(word_count * 1.3)

    if total_minutes <= 10:
        strategy = "SHORT"
        recommendation = "Video kısa. Tüm transcript'i tek seferde çekebilirsin."
    elif total_minutes <= 30:
        strategy = "MEDIUM"
        recommendation = f"Video orta uzunlukta ({total_minutes:.0f} dk). Chunk halinde çekmeni öneririm (örn: 0-600, 600-1200 saniye)."
    else:
        strategy = "LONG"
        recommendation = f"Video uzun ({total_minutes:.0f} dk, ~{estimated_tokens} token). Chunk halinde çek, yoksa çok fazla token harcarsın."

    return {
        "video_id": video_id,
        "duration_seconds": total_seconds,
        "duration_minutes": round(total_minutes, 1),
        "language": language,
        "word_count": word_count,
        "estimated_tokens": estimated_tokens,
        "strategy": strategy,
        "recommendation": recommendation,
    }


TOOL_SCHEMA = {
    "url": {
        "type": "string",
        "description": "YouTube video URL'si (örn: https://www.youtube.com/watch?v=abc123)",
    }
}

DURATION_SCHEMA = {
    "url": {
        "type": "string",
        "description": "Süresini öğrenmek istediğin YouTube video URL'si",
    }
}
