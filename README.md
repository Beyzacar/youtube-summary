# YouTube Summary — AI-Powered Visual Topic Explainer

[![Download YouTubeSummary.exe](https://img.shields.io/badge/Download-YouTubeSummary.exe%20(Windows)-2563EB?style=for-the-badge&logo=windows)](https://github.com/Beyzacar/youtube-summary/releases/latest/download/YouTubeSummary.exe)
[![GitHub Pages](https://img.shields.io/badge/Web%20Page-Open%20on%20GitHub%20Pages-0F766E?style=for-the-badge)](https://beyzacar.github.io/youtube-summary/)

**Direct Download:** Click [**YouTubeSummary.exe**](https://github.com/Beyzacar/youtube-summary/releases/latest/download/YouTubeSummary.exe) (or open [`dist/YouTubeSummary.exe`](dist/YouTubeSummary.exe) in this repository) to run immediately on Windows — no Python or installation required.

---

**YouTube Summary** is a free Windows desktop application that extracts the transcript of any YouTube video and generates a structured **topic explanation and summary with visual diagrams**, using either **local AI models on your computer (Ollama, LM Studio)** or **cloud AI APIs (Google Gemini, OpenAI, Anthropic Claude)**.

## Features
- **Local AI Support (Free & Private):** Automatically scans and uses **Ollama** or **LM Studio** models running on your own computer.
- **Cloud AI Support:** Works with Google Gemini, OpenAI (ChatGPT), Anthropic Claude, or any OpenAI-compatible endpoint (vLLM, Groq, OpenRouter, etc.).
- **Automatic Visual Infographics:** Generates a **Topic Flow Diagram (`akis_semasi.png`)** and **Section Summary Card (`ozet_karti.png`)** for every video.
- **HTML & Markdown Export:** Produces a clean, browser-ready HTML report and a Markdown document with embedded visuals.

## Quick Start
1. Download [**YouTubeSummary.exe**](https://github.com/Beyzacar/youtube-summary/releases/latest/download/YouTubeSummary.exe).
2. Paste a YouTube video link.
3. Choose your AI provider (e.g., select `Ollama` and click **Modelleri Tara / Scan Models**) or enter your API key.
4. Click **Konu Anlatımı ve Görselleri Oluştur** to generate the visual report.

## Run from Source & Build `.exe`
```powershell
pip install -r requirements.txt
python src/app.py
```

To package as a single Windows `.exe`:
```powershell
pyinstaller --noconfirm --onefile --windowed --name YouTubeSummary --paths src src/app.py
```
