"""Ozetlee Desktop GUI — YouTube Topic Explanation & Visual Summary Generator."""

from __future__ import annotations

import json
import os
import threading
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ai_providers import (
    ALL_PROVIDERS,
    DEFAULT_MODELS,
    PROVIDER_BUILTIN,
    PROVIDER_CUSTOM,
    PROVIDER_LM_STUDIO,
    PROVIDER_OLLAMA,
    detect_local_ai,
    discover_local_models,
    generate_lesson,
    pull_ollama_model,
    try_start_ollama,
)
from visual_generator import export_lesson_package
from youtube_extractor import extract_youtube_video


APP_TITLE = "Ozetlee — YouTube Görselli Konu Anlatımı"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Ozetlee"
CONFIG_FILE = CONFIG_DIR / "config.json"

OLLAMA_DOWNLOAD_URL = "https://ollama.com/download/windows"
LM_STUDIO_DOWNLOAD_URL = "https://lmstudio.ai/"


class OzetleeApp(tk.Tk):
    """Main Tkinter desktop window for Ozetlee."""

    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("800x740")
        self.minsize(720, 660)
        self.configure(bg="#F1F5F9")

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#F1F5F9")
        style.configure("Card.TFrame", background="#FFFFFF")
        style.configure("TLabel", background="#FFFFFF", font=("Segoe UI", 10), foreground="#0F172A")
        style.configure("Header.TLabel", background="#1E3A8A", foreground="#FFFFFF", font=("Segoe UI", 16, "bold"))
        style.configure("Sub.TLabel", background="#1E3A8A", foreground="#BFDBFE", font=("Segoe UI", 10))
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=8)

        self.last_html_path: Path | None = None
        self.last_output_folder: Path | None = None

        self._build_ui()
        self._load_config()
        self._on_provider_change()
        self.after(200, self._auto_detect_local_ai_async)

    def _build_ui(self) -> None:
        # Header
        header = tk.Frame(self, bg="#1E3A8A", padx=24, pady=16)
        header.pack(fill="x")
        ttk.Label(header, text="Ozetlee — YouTube Konu Anlatımı", style="Header.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Bilgisayarınızdaki yapay zekâyı otomatik algılar; kurulumsuz özet veya bulut API desteği sunar.",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        # Main Card
        card = ttk.Frame(self, style="Card.TFrame", padding=20)
        card.pack(fill="both", expand=True, padx=20, pady=14)

        # Local AI Status Bar
        self.status_label = tk.Label(
            card,
            text="Bilgisayardaki yapay zekâ uygulamaları taranıyor...",
            bg="#EFF6FF",
            fg="#1E40AF",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
            padx=12,
            pady=8,
        )
        self.status_label.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))

        # Row 1: YouTube URL
        ttk.Label(card, text="YouTube Video Linki:").grid(row=1, column=0, sticky="w", pady=5)
        self.url_var = tk.StringVar()
        ttk.Entry(card, textvariable=self.url_var, width=58).grid(row=1, column=1, columnspan=2, sticky="ew", pady=5, padx=(8, 0))

        # Row 2: AI Provider
        ttk.Label(card, text="Yapay Zekâ Sağlayıcısı:").grid(row=2, column=0, sticky="w", pady=5)
        self.provider_var = tk.StringVar(value=PROVIDER_OLLAMA)
        provider_cb = ttk.Combobox(card, textvariable=self.provider_var, values=ALL_PROVIDERS, state="readonly", width=42)
        provider_cb.grid(row=2, column=1, columnspan=2, sticky="ew", pady=5, padx=(8, 0))
        provider_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_provider_change())

        # Row 3: Model + Scan/Pull buttons
        ttk.Label(card, text="Model:").grid(row=3, column=0, sticky="w", pady=5)
        self.model_var = tk.StringVar()
        self.model_cb = ttk.Combobox(card, textvariable=self.model_var, width=34)
        self.model_cb.grid(row=3, column=1, sticky="ew", pady=5, padx=(8, 6))

        model_btns = ttk.Frame(card, style="Card.TFrame")
        model_btns.grid(row=3, column=2, sticky="ew", pady=5)
        self.scan_btn = ttk.Button(model_btns, text="Otomatik Bul", command=self._auto_detect_local_ai_async)
        self.scan_btn.pack(side="left", padx=(0, 4))
        self.pull_btn = ttk.Button(model_btns, text="Modeli İndir", command=self._start_pull_model)
        self.pull_btn.pack(side="left")

        # Row 4: Base URL
        ttk.Label(card, text="Sunucu Adresi (URL):").grid(row=4, column=0, sticky="w", pady=5)
        self.base_url_var = tk.StringVar()
        self.base_url_entry = ttk.Entry(card, textvariable=self.base_url_var)
        self.base_url_entry.grid(row=4, column=1, columnspan=2, sticky="ew", pady=5, padx=(8, 0))

        # Row 5: API Key
        ttk.Label(card, text="API Key (Bulut için):").grid(row=5, column=0, sticky="w", pady=5)
        self.api_key_var = tk.StringVar()
        self.api_key_entry = ttk.Entry(card, textvariable=self.api_key_var, show="*")
        self.api_key_entry.grid(row=5, column=1, columnspan=2, sticky="ew", pady=5, padx=(8, 0))

        # Row 6: Output Language
        ttk.Label(card, text="Anlatım Dili:").grid(row=6, column=0, sticky="w", pady=5)
        self.lang_var = tk.StringVar(value="Türkçe")
        ttk.Combobox(card, textvariable=self.lang_var, values=["Türkçe", "English"], state="readonly", width=20).grid(
            row=6, column=1, sticky="w", pady=5, padx=(8, 0)
        )

        # Row 7: Output Folder
        ttk.Label(card, text="Çıktı Klasörü:").grid(row=7, column=0, sticky="w", pady=5)
        default_out = Path.home() / "Desktop" / "Ozetlee_Ciktilar"
        if not (Path.home() / "Desktop").exists():
            default_out = Path.home() / "Ozetlee_Ciktilar"
        self.out_dir_var = tk.StringVar(value=str(default_out))
        ttk.Entry(card, textvariable=self.out_dir_var).grid(row=7, column=1, sticky="ew", pady=5, padx=(8, 6))
        ttk.Button(card, text="Seç...", command=self._choose_dir).grid(row=7, column=2, sticky="ew", pady=5)

        # Row 8: Download Local AI Apps row
        dl_frame = ttk.Frame(card, style="Card.TFrame")
        dl_frame.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(8, 4))
        ttk.Label(dl_frame, text="Bilgisayarınıza Ücretsiz Yapay Zekâ İndirin:", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        ttk.Button(dl_frame, text="⬇ Ollama İndir (Önerilen)", command=lambda: webbrowser.open(OLLAMA_DOWNLOAD_URL)).pack(side="left", padx=(0, 6))
        ttk.Button(dl_frame, text="⬇ LM Studio İndir", command=lambda: webbrowser.open(LM_STUDIO_DOWNLOAD_URL)).pack(side="left")

        # Row 9: Action Buttons
        btn_frame = ttk.Frame(card, style="Card.TFrame")
        btn_frame.grid(row=9, column=0, columnspan=3, sticky="ew", pady=(10, 8))

        self.run_btn = ttk.Button(btn_frame, text="Konu Anlatımı ve Görselleri Oluştur", style="Primary.TButton", command=self._start_generation)
        self.run_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.open_html_btn = ttk.Button(btn_frame, text="HTML Raporu Aç", command=self._open_html, state="disabled")
        self.open_html_btn.pack(side="left", padx=(0, 8))

        self.open_dir_btn = ttk.Button(btn_frame, text="Klasörü Aç", command=self._open_folder, state="disabled")
        self.open_dir_btn.pack(side="left")

        # Row 10: Progress bar
        self.progress = ttk.Progressbar(card, mode="indeterminate")
        self.progress.grid(row=10, column=0, columnspan=3, sticky="ew", pady=(4, 8))

        # Row 11-12: Status Log
        ttk.Label(card, text="İşlem Günlüğü:").grid(row=11, column=0, sticky="w")
        self.log_box = tk.Text(card, height=10, bg="#0F172A", fg="#E2E8F0", font=("Consolas", 9), wrap="word", padx=10, pady=8)
        self.log_box.grid(row=12, column=0, columnspan=3, sticky="nsew", pady=(4, 0))

        card.columnconfigure(1, weight=1)
        card.rowconfigure(12, weight=1)

    def _log(self, msg: str) -> None:
        self.after(0, lambda: (self.log_box.insert("end", msg + "\n"), self.log_box.see("end")))

    def _set_status(self, text: str, bg: str, fg: str) -> None:
        self.after(0, lambda: self.status_label.configure(text=text, bg=bg, fg=fg))

    def _auto_detect_local_ai_async(self) -> None:
        threading.Thread(target=self._auto_detect_worker, daemon=True).start()

    def _auto_detect_worker(self) -> None:
        status = detect_local_ai()
        if not status.ollama_running and status.ollama_installed:
            self._set_status("Ollama kurulu bulundu, arka planda başlatılıyor...", "#FEFCE8", "#854D0E")
            if try_start_ollama():
                status = detect_local_ai()

        if status.ollama_running:
            if status.ollama_models:
                self._set_status(
                    f"✓ Ollama algılandı! ({len(status.ollama_models)} model hazır: {', '.join(status.ollama_models[:3])})",
                    "#DCFCE7",
                    "#166534",
                )
                self.after(0, lambda: self._apply_detected_provider(PROVIDER_OLLAMA, status.ollama_models))
            else:
                self._set_status(
                    "⚠ Ollama çalışıyor ama henüz model indirilmemiş. Sağdaki 'Modeli İndir' butonuna basın.",
                    "#FEFCE8",
                    "#854D0E",
                )
                self.after(0, lambda: self._apply_detected_provider(PROVIDER_OLLAMA, DEFAULT_MODELS[PROVIDER_OLLAMA]))
        elif status.lm_studio_running:
            models = status.lm_studio_models or DEFAULT_MODELS[PROVIDER_LM_STUDIO]
            self._set_status(
                f"✓ LM Studio algılandı! (Model: {models[0]})",
                "#DCFCE7",
                "#166534",
            )
            self.after(0, lambda: self._apply_detected_provider(PROVIDER_LM_STUDIO, models))
        else:
            self._set_status(
                "ℹ Bilgisayarda Ollama/LM Studio bulunamadı — Kurulumsuz Özetleyici seçildi (veya Ollama İndir'e tıklayın).",
                "#EFF6FF",
                "#1E40AF",
            )
            self.after(0, lambda: self._apply_detected_provider(PROVIDER_BUILTIN, DEFAULT_MODELS[PROVIDER_BUILTIN]))

    def _apply_detected_provider(self, provider: str, models: list[str]) -> None:
        self.provider_var.set(provider)
        self._on_provider_change()
        self.model_cb["values"] = models
        if models:
            self.model_var.set(models[0])

    def _on_provider_change(self) -> None:
        provider = self.provider_var.get()
        models = DEFAULT_MODELS.get(provider, [])
        self.model_cb["values"] = models
        if models and self.model_var.get() not in models:
            self.model_var.set(models[0])

        if provider == PROVIDER_OLLAMA:
            self.base_url_var.set("http://localhost:11434")
            self.base_url_entry.configure(state="normal")
            self.api_key_entry.configure(state="disabled")
            self.pull_btn.configure(state="normal")
        elif provider == PROVIDER_LM_STUDIO:
            self.base_url_var.set("http://localhost:1234/v1")
            self.base_url_entry.configure(state="normal")
            self.api_key_entry.configure(state="disabled")
            self.pull_btn.configure(state="disabled")
        elif provider == PROVIDER_BUILTIN:
            self.base_url_var.set("")
            self.base_url_entry.configure(state="disabled")
            self.api_key_entry.configure(state="disabled")
            self.pull_btn.configure(state="disabled")
        elif provider == PROVIDER_CUSTOM:
            self.base_url_entry.configure(state="normal")
            self.api_key_entry.configure(state="normal")
            self.pull_btn.configure(state="disabled")
        else:
            self.base_url_var.set("")
            self.base_url_entry.configure(state="disabled")
            self.api_key_entry.configure(state="normal")
            self.pull_btn.configure(state="disabled")

    def _start_pull_model(self) -> None:
        model = self.model_var.get().strip() or "llama3.2"
        base_url = self.base_url_var.get().strip()
        self.pull_btn.configure(state="disabled")
        self.progress.start(10)
        self._log(f"[İNDİRİLİYOR] Ollama modeli indiriliyor: {model} ...")

        def worker() -> None:
            try:
                pull_ollama_model(model, base_url, log_cb=self._log)
                self._log(f"[OK] '{model}' modeli başarıyla indirildi ve kullanıma hazır!")
                self._auto_detect_worker()
            except Exception as exc:
                self._log(f"[HATA] Model indirilemedi: {exc}")
                self.after(0, lambda: messagebox.showerror("Model İndirme Hatası", str(exc)))
            finally:
                self.after(0, lambda: (self.progress.stop(), self.pull_btn.configure(state="normal")))

        threading.Thread(target=worker, daemon=True).start()

    def _choose_dir(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.out_dir_var.get())
        if chosen:
            self.out_dir_var.set(chosen)

    def _save_config(self) -> None:
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            data = {
                "provider": self.provider_var.get(),
                "model": self.model_var.get(),
                "base_url": self.base_url_var.get(),
                "lang": self.lang_var.get(),
                "out_dir": self.out_dir_var.get(),
            }
            CONFIG_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _load_config(self) -> None:
        if not CONFIG_FILE.exists():
            return
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if data.get("lang") in ("Türkçe", "English"):
                self.lang_var.set(data["lang"])
            if data.get("out_dir"):
                self.out_dir_var.set(data["out_dir"])
        except Exception:
            pass

    def _start_generation(self) -> None:
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("Eksik Bilgi", "Lütfen bir YouTube video linki girin.")
            return

        self._save_config()
        self.run_btn.configure(state="disabled")
        self.open_html_btn.configure(state="disabled")
        self.open_dir_btn.configure(state="disabled")
        self.progress.start(10)
        self.log_box.delete("1.0", "end")

        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self) -> None:
        try:
            url = self.url_var.get().strip()
            provider = self.provider_var.get()
            model = self.model_var.get().strip()
            base_url = self.base_url_var.get().strip()
            api_key = self.api_key_var.get().strip()
            lang = self.lang_var.get()
            out_dir = Path(self.out_dir_var.get().strip())

            self._log("1/3 YouTube video bilgileri ve transkript alınıyor...")
            video = extract_youtube_video(url)
            self._log(f"    Başlık: {video.title}")
            self._log(f"    Kanal: {video.author} (Altyazı dili: {video.language})")

            self._log(f"2/3 Konu anlatımı hazırlanıyor ({provider} / {model})...")
            lesson = generate_lesson(
                provider=provider,
                model=model,
                video_title=video.title,
                author=video.author,
                transcript=video.transcript_text,
                output_lang=lang,
                api_key=api_key,
                base_url=base_url,
            )

            self._log("3/3 Görseller (PNG akış şeması & özet kartı) ve HTML/Markdown hazırlanıyor...")
            html_path, md_path = export_lesson_package(lesson, video, out_dir)
            self.last_html_path = html_path
            self.last_output_folder = html_path.parent

            self._log(f"[TAMAMLANDI] Dosyalar kaydedildi: {html_path.parent}")
            self._log(f"  - HTML: {html_path.name}")
            self._log(f"  - Markdown: {md_path.name}")
            self.after(0, self._on_success)
        except Exception as exc:
            self._log(f"[HATA] {exc}")
            self.after(0, lambda: messagebox.showerror("Bilgi / Hata", str(exc)))
        finally:
            self.after(0, self._on_finish)

    def _on_success(self) -> None:
        self.open_html_btn.configure(state="normal")
        self.open_dir_btn.configure(state="normal")
        if self.last_html_path and self.last_html_path.exists():
            webbrowser.open(self.last_html_path.as_uri())

    def _on_finish(self) -> None:
        self.progress.stop()
        self.run_btn.configure(state="normal")

    def _open_html(self) -> None:
        if self.last_html_path and self.last_html_path.exists():
            webbrowser.open(self.last_html_path.as_uri())

    def _open_folder(self) -> None:
        if self.last_output_folder and self.last_output_folder.exists():
            os.startfile(str(self.last_output_folder))


if __name__ == "__main__":
    app = OzetleeApp()
    app.mainloop()
