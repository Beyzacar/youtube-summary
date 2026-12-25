"""Multi-provider AI client with automatic local AI discovery, Ollama auto-start/pull, and offline fallback."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import requests


PROVIDER_OLLAMA = "Ollama (Yerel - Ücretsiz)"
PROVIDER_LM_STUDIO = "LM Studio (Yerel - Ücretsiz)"
PROVIDER_BUILTIN = "Yerleşik Hızlı Özetleyici (Kurulumsuz / API'siz)"
PROVIDER_GEMINI = "Google Gemini (API Key)"
PROVIDER_OPENAI = "OpenAI / ChatGPT (API Key)"
PROVIDER_CLAUDE = "Anthropic Claude (API Key)"
PROVIDER_CUSTOM = "Özel OpenAI Uyumlu (vLLM, Groq, OpenRouter...)"

ALL_PROVIDERS = [
    PROVIDER_OLLAMA,
    PROVIDER_LM_STUDIO,
    PROVIDER_BUILTIN,
    PROVIDER_GEMINI,
    PROVIDER_OPENAI,
    PROVIDER_CLAUDE,
    PROVIDER_CUSTOM,
]

DEFAULT_MODELS: Dict[str, List[str]] = {
    PROVIDER_OLLAMA: ["llama3.2", "qwen2.5:7b", "gemma2", "mistral"],
    PROVIDER_LM_STUDIO: ["local-model"],
    PROVIDER_BUILTIN: ["extractive-v1"],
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


@dataclass
class LocalAIStatus:
    ollama_running: bool = False
    ollama_installed: bool = False
    ollama_models: List[str] = field(default_factory=list)
    lm_studio_running: bool = False
    lm_studio_models: List[str] = field(default_factory=list)


def find_ollama_exe() -> Optional[str]:
    """Locate ollama.exe on Windows if installed."""
    found = shutil.which("ollama")
    if found:
        return found
    candidates = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Ollama" / "ollama.exe",
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return None


def try_start_ollama() -> bool:
    """Attempt to start 'ollama serve' in the background on Windows."""
    exe = find_ollama_exe()
    if not exe:
        return False
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        [exe, "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creation_flags,
    )
    for _ in range(10):
        time.sleep(0.6)
        try:
            resp = requests.get("http://localhost:11434/api/tags", timeout=1.5)
            if resp.ok:
                return True
        except requests.RequestException:
            pass
    return False


def detect_local_ai() -> LocalAIStatus:
    """Detect running and installed local AI runtimes (Ollama & LM Studio)."""
    status = LocalAIStatus()
    status.ollama_installed = find_ollama_exe() is not None

    try:
        resp = requests.get("http://localhost:11434/api/tags", timeout=2)
        if resp.ok:
            status.ollama_running = True
            status.ollama_models = [m.get("name", "") for m in resp.json().get("models", []) if m.get("name")]
    except requests.RequestException:
        pass

    try:
        resp = requests.get("http://localhost:1234/v1/models", timeout=2)
        if resp.ok:
            status.lm_studio_running = True
            status.lm_studio_models = [m.get("id", "") for m in resp.json().get("data", []) if m.get("id")]
    except requests.RequestException:
        pass

    return status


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


def pull_ollama_model(model: str, base_url: str = "", log_cb: Optional[Callable[[str], None]] = None) -> None:
    """Download/pull a model into local Ollama with streaming progress."""
    if not detect_local_ai().ollama_running:
        if not try_start_ollama():
            raise RuntimeError(
                "Ollama bilgisayarınızda kurulu veya çalışıyor değil. Önce 'Ollama İndir' butonuyla kurun."
            )
    url = (base_url.strip() or "http://localhost:11434").rstrip("/") + "/api/pull"
    with requests.post(url, json={"name": model, "stream": True}, stream=True, timeout=600) as resp:
        resp.raise_for_status()
        last_status = ""
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                data = json.loads(line)
                st = data.get("status", "")
                if st and st != last_status and log_cb:
                    log_cb(f"    Ollama: {st}")
                    last_status = st
            except json.JSONDecodeError:
                continue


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
    clean_base = (base_url.strip() or "http://localhost:11434").rstrip("/")
    url = clean_base + "/api/chat"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.3},
    }
    try:
        resp = requests.post(url, json=payload, timeout=180)
    except requests.ConnectionError:
        if "localhost" in clean_base or "127.0.0.1" in clean_base:
            if try_start_ollama():
                resp = requests.post(url, json=payload, timeout=180)
            else:
                raise RuntimeError(
                    "Bilgisayarınızda çalışan Ollama bulunamadı.\n"
                    "• Ollama kurulu değilse 'Ollama İndir' butonunu kullanın,\n"
                    "• Veya API/kurulum gerektirmeyen 'Yerleşik Hızlı Özetleyici' seçeneğini seçin."
                )
        else:
            raise RuntimeError(f"Ollama sunucusuna bağlanılamadı: {clean_base}")

    if resp.status_code == 404:
        raise RuntimeError(
            f"'{model}' modeli Ollama'da yüklü değil. 'Modeli İndir' butonuna basarak indirebilirsiniz."
        )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def _call_openai_compatible(prompt: str, model: str, base_url: str, api_key: str, provider_name: str = "Sunucu") -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=180)
    except requests.ConnectionError:
        raise RuntimeError(
            f"{provider_name} ({base_url}) ile bağlantı kurulamadı. Uygulamanın açık ve Local Server'ın başlatılmış olduğundan emin olun."
        )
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


def _builtin_extractive_lesson(video_title: str, author: str, transcript: str, output_lang: str) -> StructuredLesson:
    """Zero-dependency offline extractive summarizer when no local/cloud LLM is used."""
    lines = [ln.strip() for ln in transcript.splitlines() if ln.strip()]
    chunk_count = min(5, max(2, len(lines) // 25))
    chunk_size = max(1, len(lines) // chunk_count)

    sections: List[LessonSection] = []
    diagram_nodes: List[str] = []

    for i in range(chunk_count):
        chunk = lines[i * chunk_size : (i + 1) * chunk_size if i < chunk_count - 1 else len(lines)]
        if not chunk:
            continue
        ts_start = re.match(r"\[([0-9:]+)\]", chunk[0])
        ts_end = re.match(r"\[([0-9:]+)\]", chunk[-1])
        ts_range = f"{ts_start.group(1) if ts_start else '00:00'} - {ts_end.group(1) if ts_end else ''}".strip(" -")

        clean_sentences = [re.sub(r"^\[[0-9:]+\]\s*", "", c) for c in chunk]
        preview = " ".join(clean_sentences[:6])
        if len(preview) > 420:
            preview = preview[:417].rsplit(" ", 1)[0] + "..."

        heading = f"Bölüm {i + 1}" if output_lang == "Türkçe" else f"Part {i + 1}"
        diagram_nodes.append(f"{heading} ({ts_start.group(1) if ts_start else ''})")
        sections.append(
            LessonSection(
                heading=heading,
                timestamp=ts_range,
                explanation=preview,
                key_points=[s for s in clean_sentences[:: max(1, len(clean_sentences) // 2)][:2] if len(s) > 15],
            )
        )

    summary = (
        f"'{video_title}' ({author}) videosunun transkripti {len(sections)} zaman dilimine ayrılarak özetlenmiştir."
        if output_lang == "Türkçe"
        else f"Transcript of '{video_title}' ({author}) organized into {len(sections)} time-based sections."
    )
    takeaways = (
        [
            "Bu özet yerleşik çevrimdışı mod ile oluşturuldu.",
            "Daha derin anlatım için Ollama veya bir API anahtarı seçebilirsiniz.",
        ]
        if output_lang == "Türkçe"
        else [
            "Generated with the built-in offline summarizer.",
            "Select Ollama or an API key for deeper AI synthesis.",
        ]
    )
    return StructuredLesson(
        title=video_title,
        summary=summary,
        sections=sections,
        diagram_nodes=diagram_nodes,
        key_takeaways=takeaways,
    )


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
    if provider == PROVIDER_BUILTIN:
        return _builtin_extractive_lesson(video_title, author, transcript, output_lang)

    prompt = _build_prompt(video_title, author, transcript, output_lang)

    if provider == PROVIDER_OLLAMA:
        raw = _call_ollama(prompt, model, base_url)
    elif provider == PROVIDER_LM_STUDIO:
        url = base_url.strip() or "http://localhost:1234/v1"
        raw = _call_openai_compatible(prompt, model, url, api_key, provider_name="LM Studio")
    elif provider == PROVIDER_GEMINI:
        raw = _call_gemini(prompt, model, api_key)
    elif provider == PROVIDER_OPENAI:
        raw = _call_openai_compatible(prompt, model, "https://api.openai.com/v1", api_key, provider_name="OpenAI")
    elif provider == PROVIDER_CLAUDE:
        raw = _call_claude(prompt, model, api_key)
    elif provider == PROVIDER_CUSTOM:
        if not base_url.strip():
            raise ValueError("Özel sağlayıcı için Base URL gereklidir.")
        raw = _call_openai_compatible(prompt, model, base_url.strip(), api_key, provider_name="Özel Sunucu")
    else:
        raise ValueError(f"Desteklenmeyen sağlayıcı: {provider}")

    return _parse_lesson_json(raw, video_title)
