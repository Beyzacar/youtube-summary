"""Multi-provider AI client supporting local (Ollama, LM Studio) and cloud (Gemini, OpenAI, Claude) models."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import requests


PROVIDER_OLLAMA = "Ollama (Yerel - Ücretsiz)"
PROVIDER_LM_STUDIO = "LM Studio (Yerel - Ücretsiz)"
PROVIDER_GEMINI = "Google Gemini (API Key)"
PROVIDER_OPENAI = "OpenAI / ChatGPT (API Key)"
PROVIDER_CLAUDE = "Anthropic Claude (API Key)"
PROVIDER_CUSTOM = "Özel OpenAI Uyumlu (vLLM, Groq, OpenRouter...)"

ALL_PROVIDERS = [
    PROVIDER_OLLAMA,
    PROVIDER_LM_STUDIO,
    PROVIDER_GEMINI,
    PROVIDER_OPENAI,
    PROVIDER_CLAUDE,
    PROVIDER_CUSTOM,
]

DEFAULT_MODELS: Dict[str, List[str]] = {
    PROVIDER_OLLAMA: ["llama3.2", "qwen2.5:7b", "gemma2", "mistral"],
    PROVIDER_LM_STUDIO: ["local-model"],
    PROVIDER_GEMINI: ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
    PROVIDER_OPENAI: ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"],
    PROVIDER_CLAUDE: ["claude-3-5-sonnet-latest", "claude-3-5-haiku-latest"],
    PROVIDER_CUSTOM: ["gpt-4o-mini"],
}


@dataclass
class LessonSection:
    heading: str
    timestamp: str
    explanation: str
    key_points: List[str] = field(default_factory=list)


@dataclass
class StructuredLesson:
    title: str
    summary: str
    sections: List[LessonSection]
    diagram_nodes: List[str]
    key_takeaways: List[str]
    raw_markdown: str = ""


def discover_local_models(provider: str, base_url: str = "") -> List[str]:
    """Discover models running locally in Ollama or LM Studio."""
    if provider == PROVIDER_OLLAMA:
        url = (base_url.strip() or "http://localhost:11434").rstrip("/") + "/api/tags"
        resp = requests.get(url, timeout=4)
        resp.raise_for_status()
        models = [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
        return models or DEFAULT_MODELS[PROVIDER_OLLAMA]

    if provider == PROVIDER_LM_STUDIO:
        url = (base_url.strip() or "http://localhost:1234/v1").rstrip("/") + "/models"
        resp = requests.get(url, timeout=4)
        resp.raise_for_status()
        models = [m.get("id", "") for m in resp.json().get("data", []) if m.get("id")]
        return models or DEFAULT_MODELS[PROVIDER_LM_STUDIO]

    return DEFAULT_MODELS.get(provider, [])


def _build_prompt(video_title: str, author: str, transcript: str, output_lang: str) -> str:
    max_chars = 32000
    trimmed = transcript[:max_chars]
    if len(transcript) > max_chars:
        trimmed += "\n... [Transkript uzunluk sınırı nedeniyle kısaltıldı]"

    lang_instruction = (
        "Yanıtı tamamen Türkçe olarak yaz." if output_lang == "Türkçe" else "Write the entire response in English."
    )

    return f"""Sen uzman bir eğitimci ve teknik içerik özetleyicisisin.
Aşağıdaki YouTube videosunun transkriptini analiz ederek anlaşılır, yapılandırılmış bir **konu anlatımı ve özet** hazırla.
{lang_instruction}

Video Başlığı: {video_title}
Kanal: {author}

ÇIKTIYI SADECE GEÇERLİ BİR JSON NESNESİ OLARAK DÖNDÜR (ekstra açıklama veya markdown kod bloğu dışında metin ekleme):
{{
  "title": "Konunun net ve açıklayıcı başlığı",
  "summary": "Videonun ana fikrini anlatan 3-4 cümlelik özet",
  "diagram_nodes": [
    "1. Adım / Ana Kavram",
    "2. Adım / Süreç",
    "3. Adım / Uygulama",
    "4. Adım / Sonuç"
  ],
  "sections": [
    {{
      "heading": "Bölüm Başlığı",
      "timestamp": "00:00 - 05:30",
      "explanation": "Konunun anlaşılır, öğretici açıklaması (2-4 cümle).",
      "key_points": ["Önemli nokta 1", "Önemli nokta 2"]
    }}
  ],
  "key_takeaways": [
    "Ana çıkarım veya ipucu 1",
    "Ana çıkarım veya ipucu 2",
    "Ana çıkarım veya ipucu 3"
  ]
}}

Transkript:
{trimmed}
"""


def _call_ollama(prompt: str, model: str, base_url: str) -> str:
    url = (base_url.strip() or "http://localhost:11434").rstrip("/") + "/api/chat"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.3},
    }
    resp = requests.post(url, json=payload, timeout=180)
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def _call_openai_compatible(prompt: str, model: str, base_url: str, api_key: str) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=180)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _call_gemini(prompt: str, model: str, api_key: str) -> str:
    if not api_key.strip():
        raise ValueError("Google Gemini için API Key gereklidir.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key.strip()}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3},
    }
    resp = requests.post(url, json=payload, timeout=180)
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _call_claude(prompt: str, model: str, api_key: str) -> str:
    if not api_key.strip():
        raise ValueError("Anthropic Claude için API Key gereklidir.")
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key.strip(),
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": model,
        "max_tokens": 4096,
        "temperature": 0.3,
        "messages": [{"role": "user", "content": prompt}],
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=180)
    resp.raise_for_status()
    return resp.json()["content"][0]["text"]


def _parse_lesson_json(raw_text: str, fallback_title: str) -> StructuredLesson:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(1)

    try:
        data = json.loads(cleaned)
        sections = [
            LessonSection(
                heading=str(s.get("heading", "Bölüm")),
                timestamp=str(s.get("timestamp", "")),
                explanation=str(s.get("explanation", "")),
                key_points=[str(p) for p in s.get("key_points", [])],
            )
            for s in data.get("sections", [])
        ]
        if not sections:
            sections = [
                LessonSection(
                    heading="Genel Anlatım",
                    timestamp="",
                    explanation=str(data.get("summary", raw_text[:800])),
                    key_points=[],
                )
            ]
        return StructuredLesson(
            title=str(data.get("title") or fallback_title),
            summary=str(data.get("summary") or ""),
            sections=sections,
            diagram_nodes=[str(n) for n in data.get("diagram_nodes", [])][:6],
            key_takeaways=[str(k) for k in data.get("key_takeaways", [])],
            raw_markdown=raw_text,
        )
    except Exception:
        # Graceful fallback if a small local model did not output strict JSON
        return StructuredLesson(
            title=fallback_title,
            summary=raw_text[:500].strip(),
            sections=[
                LessonSection(
                    heading="Konu Anlatımı",
                    timestamp="",
                    explanation=raw_text.strip(),
                    key_points=[],
                )
            ],
            diagram_nodes=["Video Girişi", "Ana Kavramlar", "Uygulama", "Özet"],
            key_takeaways=["Yapay zekâ çıktısı serbest metin olarak üretildi."],
            raw_markdown=raw_text,
        )


def generate_lesson(
    provider: str,
    model: str,
    video_title: str,
    author: str,
    transcript: str,
    output_lang: str = "Türkçe",
    api_key: str = "",
    base_url: str = "",
) -> StructuredLesson:
    """Call the selected AI provider and return a StructuredLesson."""
    prompt = _build_prompt(video_title, author, transcript, output_lang)

    if provider == PROVIDER_OLLAMA:
        raw = _call_ollama(prompt, model, base_url)
    elif provider == PROVIDER_LM_STUDIO:
        url = base_url.strip() or "http://localhost:1234/v1"
        raw = _call_openai_compatible(prompt, model, url, api_key)
    elif provider == PROVIDER_GEMINI:
        raw = _call_gemini(prompt, model, api_key)
    elif provider == PROVIDER_OPENAI:
        raw = _call_openai_compatible(prompt, model, "https://api.openai.com/v1", api_key)
    elif provider == PROVIDER_CLAUDE:
        raw = _call_claude(prompt, model, api_key)
    elif provider == PROVIDER_CUSTOM:
        if not base_url.strip():
            raise ValueError("Özel sağlayıcı için Base URL gereklidir.")
        raw = _call_openai_compatible(prompt, model, base_url.strip(), api_key)
    else:
        raise ValueError(f"Desteklenmeyen sağlayıcı: {provider}")

    return _parse_lesson_json(raw, video_title)
