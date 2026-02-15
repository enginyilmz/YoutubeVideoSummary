"""
FastAPI Backend — Gerçek Agent Versiyonu (Gemini)
=================================================
Artık pipeline yok. Agent'a sadece görevi söylüyoruz,
Gemini hangi tool'u çağıracağına kendisi karar veriyor.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .agent import Agent, Tool
from .tools.transcript import fetch_transcript, TOOL_SCHEMA as TRANSCRIPT_SCHEMA
from .tools.video_info import get_video_info, get_video_duration, DURATION_SCHEMA
from .tools.cache import check_cache, save_to_cache, CHECK_CACHE_SCHEMA, SAVE_CACHE_SCHEMA

app = FastAPI(title="YouTube Video Summary Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Request/Response modelleri ---

class SummarizeRequest(BaseModel):
    url: str
    full_transcript: bool = False


class StepInfo(BaseModel):
    type: str
    content: str
    tool_name: str | None = None


class UsageInfo(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class VideoInfo(BaseModel):
    title: str | None = None
    author: str | None = None
    thumbnail_url: str | None = None


class SummarizeResponse(BaseModel):
    success: bool
    answer: str | None = None
    steps: list[StepInfo] = []
    iterations: int = 0
    model: str | None = None
    usage: UsageInfo | None = None
    video_info: VideoInfo | None = None
    error: str | None = None


# --- Agent oluştur ---

SYSTEM_PROMPT = """Sen bir YouTube video özetleme asistanısın.
Token maliyetine dikkat eden, verimli çalışan bir agent'sın.

ÇALIŞMA SIRASI (her zaman bu sırayı takip et):

ADIM 1 — Video süresini öğren:
  → get_video_duration ile videonun uzunluğunu ve tahmini token maliyetini öğren.
  → Bu bilgiyle strateji belirle:
     • SHORT (≤10 dk): Tüm transcript'i tek seferde çek.
     • MEDIUM (10-30 dk): 10'ar dakikalık chunk'lar halinde çek.
     • LONG (>30 dk): 10'ar dakikalık chunk'lar halinde çek.

ADIM 2 — Transcript çek (stratejiye göre):
  → fetch_transcript aracını kullan.
  → Kısa videolar: start_seconds=0, end_seconds boş bırak.
  → Orta/uzun videolar: chunk'lar halinde çek.
     Örnek: İlk chunk → start_seconds=0, end_seconds=600
            İkinci chunk → start_seconds=600, end_seconds=1200
     Her chunk'ı aldıktan sonra analiz et, yeterli bilgi topladıysan durabilirsin.

ADIM 3 — Özeti oluştur ve kaydet:
  → Özeti oluşturduktan sonra save_to_cache ile kaydet.

TOKEN TASARRUFU KURALLARI:
- Kısa videolarda bile gereksiz yere chunk'lama.
- Uzun videolarda tüm transcript'i tek seferde çekme, chunk'la.

Özet formatı:

**Başlık Önerisi:** [videonun konusuna uygun bir başlık]

**Özet:** [3-5 cümlelik özet]

**Ana Noktalar:**
- [nokta 1]
- [nokta 2]
- [nokta 3]
- [nokta 4]
- [nokta 5]

Her zaman Türkçe yanıt ver. Transkript farklı dilde olsa bile özeti Türkçe yaz."""


def create_agent() -> Agent:
    """
    Gerçek agent oluştur.
    Agent artık kendi stratejisini belirliyor:
    - Önce cache kontrol eder
    - Video süresine bakarak chunk stratejisi seçer
    - Token harcamasını minimize eder
    """
    agent = Agent(
        name="YouTube Summarizer Agent",
        system_prompt=SYSTEM_PROMPT,
    )

    # Tool sırası önemli — agent'a düşünce akışını yansıtır
    # NOT: Cache kontrolü endpoint seviyesinde yapılıyor (0 token).
    #      Agent'a sadece zeka gerektiren tool'lar verildi.

    # 1. Video süresi (ucuz keşif — transcript çekmeden önce strateji belirle)
    agent.register_tool(Tool(
        name="get_video_duration",
        description="Videonun süresini, kelime sayısını ve tahmini token maliyetini döndürür. Transcript çekmeden ÖNCE çağır ki strateji belirleyesin (SHORT/MEDIUM/LONG).",
        parameters=DURATION_SCHEMA,
        fn=get_video_duration,
    ))

    # 2. Transcript çekme (en pahalı operasyon — chunk desteği var)
    agent.register_tool(Tool(
        name="fetch_transcript",
        description="YouTube videosundan transkript çeker. start_seconds ve end_seconds ile belirli bir zaman aralığını çekebilirsin. Uzun videolarda chunk halinde çek (örn: 0-600, 600-1200).",
        parameters=TRANSCRIPT_SCHEMA,
        fn=fetch_transcript,
    ))

    # 3. Cache'e kaydet (özetledikten sonra kaydet)
    agent.register_tool(Tool(
        name="save_to_cache",
        description="Oluşturulan özeti cache'e kaydeder. Özet oluşturduktan sonra mutlaka çağır.",
        parameters=SAVE_CACHE_SCHEMA,
        fn=save_to_cache,
    ))

    return agent


# --- Endpoint'ler ---

@app.get("/api/health")
async def health():
    return {"status": "ok", "agent": "YouTube Summarizer Agent (Real Agent)"}


@app.post("/api/summarize", response_model=SummarizeResponse)
async def summarize(request: SummarizeRequest):
    """
    Agent'a doğal dilde görev ver.
    Gemini düşünür, tool çağırır, özetler.

    HİBRİT YAKLAŞIM:
    - Cache kontrolü → endpoint seviyesinde (0 token, deterministik)
    - Özetleme stratejisi → agent seviyesinde (zeka gerektiriyor)
    """
    # Video bilgisini agent dışında çek (thumbnail için)
    video_info = None
    try:
        info = await get_video_info({"url": request.url})
        video_info = VideoInfo(
            title=info.get("title"),
            author=info.get("author"),
            thumbnail_url=info.get("thumbnail_url"),
        )
    except Exception:
        pass  # Video bilgisi alınamazsa da devam et

    # ── Cache kontrolü (0 token — agent'a sormaya gerek yok) ──
    cached = await check_cache({"url": request.url})
    if cached.get("found"):
        return SummarizeResponse(
            success=True,
            answer=cached["summary"],
            steps=[StepInfo(type="cache_hit", content="Cache'den döndürüldü (0 token)")],
            iterations=0,
            model="cache",
            usage=UsageInfo(input_tokens=0, output_tokens=0, total_tokens=0),
            video_info=video_info,
        )

    # ── Cache'de yok → Agent çalışsın (zeka gerektiren kısım) ──
    try:
        agent = create_agent()
        task = f"Bu YouTube videosunu özetle: {request.url}"
        result = await agent.run(task)
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "quota" in error_msg.lower() or "RESOURCE_EXHAUSTED" in error_msg:
            error_msg = "API kota limiti aşıldı. Biraz bekleyip tekrar deneyin."
        return SummarizeResponse(success=False, error=error_msg, video_info=video_info)

    if not result["success"]:
        return SummarizeResponse(
            success=False,
            error=result.get("error"),
            steps=[StepInfo(**s) for s in result["steps"]],
            iterations=result.get("iterations", 0),
            video_info=video_info,
        )

    return SummarizeResponse(
        success=True,
        answer=result["answer"],
        steps=[StepInfo(**s) for s in result["steps"]],
        iterations=result.get("iterations", 0),
        model=result.get("model"),
        usage=UsageInfo(**result["usage"]) if result.get("usage") else None,
        video_info=video_info,
    )
