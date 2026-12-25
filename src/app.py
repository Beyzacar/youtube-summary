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
    PROVIDER_CUSTOM,
    PROVIDER_LM_STUDIO,
    PROVIDER_OLLAMA,
    discover_local_models,
    generate_lesson,
)
from visual_generator import export_lesson_package
from youtube_extractor import extract_youtube_video


APP_TITLE = "Ozetlee — YouTube Görselli Konu Anlatımı"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Ozetlee"
CONFIG_FILE = CONFIG_DIR / "config.json"


class OzetleeApp(tk.Tk):
    """Main Tkinter desktop window for Ozetlee."""

    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("760x680")
        self.minsize(680, 620)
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

    def _build_ui(self) -> None:
        # Header
        header = tk.Frame(self, bg="#1E3A8A", padx=24, pady=16)
        header.pack(fill="x")
        ttk.Label(header, text="Ozetlee — YouTube Konu Anlatımı", style="Header.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Kendi bilgisayarınızdaki (Ollama / LM Studio) veya bulut (Gemini / OpenAI / Claude) yapay zekâyı seçin.",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        # Main Card
        card = ttk.Frame(self, style="Card.TFrame", padding=20)
        card.pack(fill="both", expand=True, padx=20, pady=16)

        # Row 0: YouTube URL
        ttk.Label(card, text="YouTube Video Linki:").grid(row=0, column=0, sticky="w", pady=6)
        self.url_var = tk.StringVar()
        ttk.Entry(card, textvariable=self.url_var, width=58).grid(row=0, column=1, columnspan=2, sticky="ew", pady=6, padx=(8, 0))

        # Row 1: AI Provider
        ttk.Label(card, text="Yapay Zekâ Sağlayıcısı:").grid(row=1, column=0, sticky="w", pady=6)
        self.provider_var = tk.StringVar(value=PROVIDER_OLLAMA)
        provider_cb = ttk.Combobox(card, textvariable=self.provider_var, values=ALL_PROVIDERS, state="readonly", width=42)
        provider_cb.grid(row=1, column=1, columnspan=2, sticky="ew", pady=6, padx=(8, 0))
        provider_cb.bind("<<ComboboxSelected>>", lambda _e: self._on_provider_change())

        # Row 2: Model + Refresh button
        ttk.Label(card, text="Model:").grid(row=2, column=0, sticky="w", pady=6)
        self.model_var = tk.StringVar()
        self.model_cb = ttk.Combobox(card, textvariable=self.model_var, width=38)
        self.model_cb.grid(row=2, column=1, sticky="ew", pady=6, padx=(8, 6))
        self.scan_btn = ttk.Button(card, text="Modelleri Tara", command=self._scan_models)
        self.scan_btn.grid(row=2, column=2, sticky="ew", pady=6)

        # Row 3: Base URL
        ttk.Label(card, text="Sunucu Adresi (URL):").grid(row=3, column=0, sticky="w", pady=6)
        self.base_url_var = tk.StringVar()
        self.base_url_entry = ttk.Entry(card, textvariable=self.base_url_var)
        self.base_url_entry.grid(row=3, column=1, columnspan=2, sticky="ew", pady=6, padx=(8, 0))

        # Row 4: API Key
        ttk.Label(card, text="API Key (Bulut için):").grid(row=4, column=0, sticky="w", pady=6)
        self.api_key_var = tk.StringVar()
        self.api_key_entry = ttk.Entry(card, textvariable=self.api_key_var, show="*")
        self.api_key_entry.grid(row=4, column=1, columnspan=2, sticky="ew", pady=6, padx=(8, 0))

        # Row 5: Output Language
        ttk.Label(card, text="Anlatım Dili:").grid(row=5, column=0, sticky="w", pady=6)
        self.lang_var = tk.StringVar(value="Türkçe")
        ttk.Combobox(card, textvariable=self.lang_var, values=["Türkçe", "English"], state="readonly", width=20).grid(
            row=5, column=1, sticky="w", pady=6, padx=(8, 0)
        )

        # Row 6: Output Folder
        ttk.Label(card, text="Çıktı Klasörü:").grid(row=6, column=0, sticky="w", pady=6)
        default_out = Path.home() / "Desktop" / "Ozetlee_Ciktilar"
        if not (Path.home() / "Desktop").exists():
            default_out = Path.home() / "Ozetlee_Ciktilar"
        self.out_dir_var = tk.StringVar(value=str(default_out))
        ttk.Entry(card, textvariable=self.out_dir_var).grid(row=6, column=1, sticky="ew", pady=6, padx=(8, 6))
        ttk.Button(card, text="Seç...", command=self._choose_dir).grid(row=6, column=2, sticky="ew", pady=6)

        # Action Buttons
        btn_frame = ttk.Frame(card, style="Card.TFrame")
        btn_frame.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(14, 10))

        self.run_btn = ttk.Button(btn_frame, text="Konu Anlatımı ve Görselleri Oluştur", style="Primary.TButton", command=self._start_generation)
        self.run_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.open_html_btn = ttk.Button(btn_frame, text="HTML Raporu Aç", command=self._open_html, state="disabled")
        self.open_html_btn.pack(side="left", padx=(0, 8))

        self.open_dir_btn = ttk.Button(btn_frame, text="Klasörü Aç", command=self._open_folder, state="disabled")
        self.open_dir_btn.pack(side="left")

        # Progress bar
        self.progress = ttk.Progressbar(card, mode="indeterminate")
        self.progress.grid(row=8, column=0, columnspan=3, sticky="ew", pady=(4, 10))

        # Status Log
        ttk.Label(card, text="İşlem Günlüğü:").grid(row=9, column=0, sticky="w")
        self.log_box = tk.Text(card, height=11, bg="#0F172A", fg="#E2E8F0", font=("Consolas", 9), wrap="word", padx=10, pady=8)
        self.log_box.grid(row=10, column=0, columnspan=3, sticky="nsew", pady=(6, 0))

        card.columnconfigure(1, weight=1)
        card.rowconfigure(10, weight=1)

    def _log(self, msg: str) -> None:
        self.after(0, lambda: (self.log_box.insert("end", msg + "\n"), self.log_box.see("end")))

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
            self.scan_btn.configure(state="normal")
        elif provider == PROVIDER_LM_STUDIO:
            self.base_url_var.set("http://localhost:1234/v1")
            self.base_url_entry.configure(state="normal")
            self.api_key_entry.configure(state="disabled")
            self.scan_btn.configure(state="normal")
        elif provider == PROVIDER_CUSTOM:
            self.base_url_entry.configure(state="normal")
            self.api_key_entry.configure(state="normal")
            self.scan_btn.configure(state="disabled")
        else:
            self.base_url_var.set("")
            self.base_url_entry.configure(state="disabled")
            self.api_key_entry.configure(state="normal")
            self.scan_btn.configure(state="disabled")

    def _scan_models(self) -> None:
        provider = self.provider_var.get()
        base_url = self.base_url_var.get()
        try:
            models = discover_local_models(provider, base_url)
            self.model_cb["values"] = models
            if models:
                self.model_var.set(models[0])
            self._log(f"[OK] {len(models)} yerel model bulundu: {', '.join(models)}")
        except Exception as exc:
            self._log(f"[UYARI] Yerel modeller taranamadı ({exc}). Ollama veya LM Studio'nun açık olduğundan emin olun.")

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
            if data.get("provider") in ALL_PROVIDERS:
                self.provider_var.set(data["provider"])
            if data.get("model"):
                self.model_var.set(data["model"])
            if data.get("base_url"):
                self.base_url_var.set(data["base_url"])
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

        thread = threading.Thread(target=self._worker, daemon=True)
        thread.start()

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

            self._log(f"2/3 Yapay zekâ ({provider} / {model}) konu anlatımını oluşturuyor...")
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
            self.after(0, lambda: messagebox.showerror("Hata", str(exc)))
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
