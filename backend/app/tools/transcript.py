"""
Transcript Tool - YouTube'dan transkript çeken araç
====================================================
Bu araç artık CLAUDE tarafından çağrılıyor.

Önceki versiyon: Pipeline onu otomatik çağırıyordu
Yeni versiyon:   Claude "Bu videonun transkriptini çekmem lazım" diye
                 DÜŞÜNÜYOR ve bu tool'u çağırmaya KARAR VERİYOR.

Claude bu tool'u çağırırken şunu yapar:
  {"name": "fetch_transcript", "input": {"url": "https://youtube.com/watch?v=..."}}
"""

import re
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


async def fetch_transcript(input_data: dict) -> dict:
    """
    YouTube videosunun transkriptini çeker.

    Agent istediği zaman aralığını belirtebilir:
    - start_seconds: Başlangıç saniyesi (default: 0)
    - end_seconds: Bitiş saniyesi (default: tüm video)

    Bu sayede agent uzun videoları chunk'lar halinde çekebilir
    ve token harcamasını kontrol edebilir.
    """
    url = input_data.get("url")
    if not url:
        raise ValueError("URL gerekli")

    start_seconds = int(input_data.get("start_seconds", "0"))
    end_seconds_str = input_data.get("end_seconds", "")
    end_seconds = int(end_seconds_str) if end_seconds_str else None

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

    # Zaman aralığına göre filtrele
    snippets = [
        s for s in fetched
        if s.start >= start_seconds and (end_seconds is None or s.start < end_seconds)
    ]

    has_more = any(s.start >= (end_seconds or float("inf")) for s in fetched)

    full_text = " ".join(snippet.text for snippet in snippets)
    word_count = len(full_text.split())

    return {
        "video_id": video_id,
        "transcript": full_text,
        "language": language,
        "transcript_length": len(full_text),
        "word_count": word_count,
        "estimated_tokens": int(word_count * 1.3),
        "start_seconds": start_seconds,
        "end_seconds": end_seconds,
        "has_more": has_more,
    }


# Tool'un JSON Schema tanımı — Agent bu şemayı okuyarak
# hangi parametreleri göndereceğini bilir
TOOL_SCHEMA = {
    "url": {
        "type": "string",
        "description": "YouTube video URL'si (örn: https://www.youtube.com/watch?v=abc123)",
    },
    "start_seconds": {
        "type": "string",
        "description": "Transkriptin başlangıç saniyesi (default: 0). Chunk halinde çekmek için kullan.",
    },
    "end_seconds": {
        "type": "string",
        "description": "Transkriptin bitiş saniyesi (boş bırakılırsa sonuna kadar çeker). Chunk halinde çekmek için kullan.",
    },
}
