# Ozetlee — Yapay Zekâ Destekli YouTube Görselli Konu Anlatımı

**Ozetlee**, herhangi bir YouTube videosunun transkriptini alıp **kendi bilgisayarınızda çalışan yerel yapay zekâları (Ollama, LM Studio)** veya **bulut API'lerini (Google Gemini, OpenAI, Anthropic Claude)** kullanarak görsellerle desteklenmiş kapsamlı bir **konu anlatımı ve özet** oluşturan ücretsiz Windows masaüstü uygulamasıdır.

## Özellikler
- **Yerel Yapay Zekâ Desteği (Ücretsiz & Gizli):** Bilgisayarınızdaki **Ollama** veya **LM Studio** modellerini tek tıkla otomatik tarar ve kullanır.
- **Bulut Yapay Zekâ Desteği:** Google Gemini, OpenAI (ChatGPT), Anthropic Claude veya OpenAI uyumlu herhangi bir API ile çalışır.
- **Otomatik Görsel Üretimi:** Her video için otomatik olarak **Konu Akış Şeması (`akis_semasi.png`)** ve **Bölüm Özet Kartı (`ozet_karti.png`)** üretir.
- **HTML & Markdown Çıktısı:** Görsellerle zenginleştirilmiş, tarayıcıda açılabilen modern bir HTML raporu ve Markdown dosyası oluşturur.

## Kullanım (`.exe` ile)
1. [Releases](../../releases) sayfasından `Ozetlee.exe` dosyasını indirin ve çalıştırın (kurulum gerektirmez).
2. YouTube video linkini yapıştırın.
3. Bilgisayarınızdaki yapay zekâ sağlayıcısını seçin (ör. `Ollama` seçip **Modelleri Tara** butonuna basın) veya API anahtarınızı girin.
4. **Konu Anlatımı ve Görselleri Oluştur** butonuna tıklayın.

## Kaynak Koddan Çalıştırma ve Derleme
```powershell
pip install -r requirements.txt
python src/app.py
```

`.exe` dosyası oluşturmak için:
```powershell
pyinstaller --noconfirm --onefile --windowed --name Ozetlee --paths src src/app.py
```
