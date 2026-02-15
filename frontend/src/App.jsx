import { useState } from "react";
import "./App.css";

const API_URL = "http://localhost:8000";

// Step tiplerine göre ikonlar ve renkler
const STEP_CONFIG = {
  thinking: { icon: "\uD83E\uDDE0", label: "Agent Düşünüyor" },
  tool_call: { icon: "\uD83D\uDD27", label: "Araç Çağrılıyor" },
  tool_result: { icon: "\u2705", label: "Araç Tamamlandı" },
  final_answer: { icon: "\uD83C\uDFAF", label: "Görev Tamamlandı" },
};

function App() {
  const [url, setUrl] = useState("");
  const [fullTranscript, setFullTranscript] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!url.trim()) return;

    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/api/summarize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url, full_transcript: fullTranscript }),
      });

      const data = await response.json();

      if (data.success) {
        setResult(data);
      } else {
        setError(data.error || "Bir hata oluştu");
      }
    } catch (err) {
      setError("Backend'e bağlanılamadı. Server çalışıyor mu?");
    } finally {
      setLoading(false);
    }
  };

  // Markdown bold'ları HTML'e çevir
  const formatAnswer = (text) => {
    if (!text) return "";
    return text
      .split("\n")
      .map((line, i) => {
        const formatted = line.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
        if (line.startsWith("- ")) {
          return `<li key="${i}">${formatted.slice(2)}</li>`;
        }
        return `<p key="${i}">${formatted}</p>`;
      })
      .join("");
  };

  return (
    <div className="app">
      <header className="header">
        <h1>YouTube Video Summarizer</h1>
        <p className="subtitle">Gerçek AI Agent — Gemini karar veriyor</p>
      </header>

      <form onSubmit={handleSubmit} className="form">
        <div className="form-row">
          <input
            type="text"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="YouTube video linkini yapıştır..."
            className="input"
            disabled={loading}
          />
          <button type="submit" className="button" disabled={loading || !url.trim()}>
            {loading ? "Agent Çalışıyor..." : "Özetle"}
          </button>
        </div>
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={fullTranscript}
            onChange={(e) => setFullTranscript(e.target.checked)}
            disabled={loading}
          />
          <span>Tüm videoyu özetle (daha fazla token harcar)</span>
        </label>
      </form>

      {loading && (
        <div className="steps">
          <h3>Agent Çalışıyor</h3>
          <p className="loading-text">
            Agent düşünüyor, hangi aracı kullanacağına karar veriyor...
          </p>
          <div className="loader"></div>
        </div>
      )}

      {error && (
        <div className="error-card">
          <p>{error}</p>
        </div>
      )}

      {result && (
        <div className="result">
          {/* Video Thumbnail + Bilgi */}
          {result.video_info && (
            <div className="video-header">
              {result.video_info.thumbnail_url && (
                <img
                  src={result.video_info.thumbnail_url}
                  alt={result.video_info.title || "Video thumbnail"}
                  className="video-thumbnail"
                />
              )}
              <div className="video-meta">
                {result.video_info.title && (
                  <h2 className="video-title">{result.video_info.title}</h2>
                )}
                {result.video_info.author && (
                  <p className="video-author">{result.video_info.author}</p>
                )}
              </div>
            </div>
          )}

          {/* Agent'ın yanıtı */}
          <div
            className="result-section answer"
            dangerouslySetInnerHTML={{ __html: formatAnswer(result.answer) }}
          />

          {/* Model & Token Bilgisi */}
          {result.usage && (
            <div className="result-section usage-info">
              <div className="usage-grid">
                <div className="usage-item">
                  <span className="usage-label">Model</span>
                  <span className="usage-value">{result.model}</span>
                </div>
                <div className="usage-item">
                  <span className="usage-label">Input Token</span>
                  <span className="usage-value">{result.usage.input_tokens.toLocaleString()}</span>
                </div>
                <div className="usage-item">
                  <span className="usage-label">Output Token</span>
                  <span className="usage-value">{result.usage.output_tokens.toLocaleString()}</span>
                </div>
                <div className="usage-item">
                  <span className="usage-label">Toplam Token</span>
                  <span className="usage-value">{result.usage.total_tokens.toLocaleString()}</span>
                </div>
              </div>
            </div>
          )}

          {/* Agent Raporu */}
          <div className="result-section agent-report">
            <h3>Agent Raporu ({result.iterations} iterasyon)</h3>
            <p className="report-desc">
              Agent'ın bu görevi tamamlarken attığı adımlar:
            </p>
            <div className="step-list">
              {result.steps?.map((step, i) => {
                const config = STEP_CONFIG[step.type] || { icon: "\u25CB", label: step.type };
                return (
                  <div key={i} className={`step ${step.type}`}>
                    <span className="step-icon">{config.icon}</span>
                    <div className="step-detail">
                      <span className="step-label">{config.label}</span>
                      {step.tool_name && (
                        <span className="step-tool">{step.tool_name}</span>
                      )}
                      {step.type === "thinking" && (
                        <p className="step-thinking">{step.content}</p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}

      <footer className="footer">
        <p>
          Gerçek AI Agent: Gemini tool'ları KENDİSİ seçer, sırayı KENDİSİ belirler
        </p>
      </footer>
    </div>
  );
}

export default App;
