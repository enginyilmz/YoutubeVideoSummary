"""
Cache Tool - Agent'ın kendi hafızası
====================================

NEDEN BU TOOL VAR?
Önceki versiyonda cache'i BİZ (developer) hardcoded yapmıştık.
Ama asıl agentic yaklaşım: agent'a cache tool'u ver, KENDİSİ karar versin.

Agent şöyle düşünecek:
  "Kullanıcı bir video linki verdi. Önce cache'e bakayım,
   daha önce özetlemiş miydim? Evet → direkt döndür.
   Hayır → transkript çek, özetle, sonra cache'e kaydet."

Bu, agent'ın GERÇEKTEN düşünmesi demek.
"""

import json
import os

# Cache dosyası — sunucu restart olsa bile kalıcı
_CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", ".cache")
_CACHE_FILE = os.path.join(_CACHE_DIR, "summaries.json")


def _load_cache() -> dict:
    """Cache dosyasını oku."""
    if os.path.exists(_CACHE_FILE):
        with open(_CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_cache(cache: dict):
    """Cache dosyasına yaz."""
    os.makedirs(_CACHE_DIR, exist_ok=True)
    with open(_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


async def check_cache(input_data: dict) -> dict:
    """
    Daha önce özetlenmiş bir video var mı kontrol et.
    Agent bunu çağırarak "bu videoyu daha önce özetledim mi?" diye sorar.
    """
    url = input_data.get("url", "")
    cache = _load_cache()

    if url in cache:
        return {
            "found": True,
            "summary": cache[url]["summary"],
            "message": "Bu video daha önce özetlenmiş. Tekrar özetlemeye gerek yok.",
        }

    return {
        "found": False,
        "message": "Bu video daha önce özetlenmemiş. Transkript çekip özetlemelisin.",
    }


async def save_to_cache(input_data: dict) -> dict:
    """
    Özetlenen videoyu cache'e kaydet.
    Agent işini bitirdikten sonra "bunu kaydedeyim, bir daha lazım olursa
    tekrar uğraşmam" diye düşünerek bu tool'u çağırır.
    """
    url = input_data.get("url", "")
    summary = input_data.get("summary", "")

    if not url or not summary:
        return {"error": "URL ve summary gerekli"}

    cache = _load_cache()
    cache[url] = {"summary": summary}
    _save_cache(cache)

    return {
        "saved": True,
        "message": "Özet cache'e kaydedildi. Aynı video tekrar sorulursa hızlıca döndürebilirsin.",
    }


# Tool şemaları — Agent bu şemaları okuyarak parametreleri bilir

CHECK_CACHE_SCHEMA = {
    "url": {
        "type": "string",
        "description": "Kontrol edilecek YouTube video URL'si",
    }
}

SAVE_CACHE_SCHEMA = {
    "url": {
        "type": "string",
        "description": "Cache'e kaydedilecek videonun URL'si",
    },
    "summary": {
        "type": "string",
        "description": "Videonun özet metni (Markdown formatında)",
    },
}
