# Decision Core — Proje Özeti

Bu dosya, proje kapsamında şimdiye kadar yapılan çalışmaları ve mevcut
uygulamanın neler sunduğunu özetler.

## Projenin gelişimi

1. **İlk fikir:** Elektrik maliyeti ve sıcaklık gibi koşullara göre ertelenebilir
   iş yüklerini yöneten bir Python zamanlayıcısı gündeme geldi.
2. **Decision Core:** Proje daha sonra dağıtık sistemlerdeki düğüm yüklerini
   izleyen, risk hesaplayan ve müdahale öneren bir Python uygulamasına dönüştü.
3. **Görsel arayüz:** Kullanıcının tercih ettiği terminal tarzı koyu tema ile
   tarayıcı dashboard’u oluşturuldu.
4. **Canlı piyasa takibi:** Dashboard, Binance Spot’ın herkese açık verileriyle
   BTCUSDT ve ETHUSDT analiz edecek şekilde geliştirildi.

## Tamamlanan çalışmalar

### Karar motoru ve servis

- Düğümler arası yük yayılımını, kısa vadeli riski ve müdahale maliyetlerini
  modelleyen Python karar motoru.
- Yük simülasyonu, stres/benchmark araçları, CLI ve kalıcı çalışma durumu.
- HTTP/JSON API:
  - `GET /health`
  - `GET /status`
  - `POST /step`
  - `POST /reset`
- API isteklerinde alan ve veri tipi doğrulamaları, JSON hata yanıtları ve
  karar denetim kaydı.
- Kurulum ve komut satırı giriş noktaları için paket yapılandırması.

### Canlı kripto piyasası analizi

- Binance Spot public API üzerinden BTCUSDT ve ETHUSDT verisi; kimlik bilgisi
  veya borsa hesabı gerektirmez.
- Bir dakikalık mumlar ve yaklaşık 15 saniyede bir yenilenen piyasa verisi.
- Dashboard’da fiyat, 24 saatlik değişim, günlük aralık ve son fiyat grafiği.
- Analizde kullanılan göstergeler:
  - EMA 9/21 eğilimi
  - 15 ve 60 dakikalık getiri
  - RSI(14)
  - Son 30 dakikalık gerçekleşen volatilite
  - Tamamlanmış mum hacminin yakın dönem ortalamasına oranı
- Sinyaller, göstergelerin yön uyumuna göre açıklanır; yüksek risk veya
  belirsizlikte bekleme/teyit uyarısı verilir.
- Veri güncelliği, feed hataları ve eski veri durumu gösterilir.
- Analizler kural tabanlıdır; başarı olasılığı veya kesin tahmin olarak
  sunulmaz.

### İnsan onay akışı ve erişim

- Sinyaller için onaylama veya reddetme kaydı.
- İnceleme kayıtları `market_reviews.jsonl` dosyasına yazılır.
- Bu kayıt yalnızca insan incelemesini tutar; **borsaya emir göndermez**.
- API token’ı ayarlandığında piyasa verisi ve durum değiştiren API uçları
  Bearer token ile korunur. Token bu özette özellikle yer almıyor.
- Mevcut demo, geçici Cloudflare Quick Tunnel üzerinden erişilebilir:
  <https://raleigh-monitor-parcel-twist.trycloudflare.com>
  Bu adres geçicidir ve tünel yeniden başlatılırsa değişebilir.

## Önemli dosyalar

- `api_server.py` — HTTP API, kimlik doğrulama ve servis başlatma.
- `market_data.py` — Binance verisi, göstergeler, sinyaller ve inceleme kayıtları.
- `dashboard.py` — Terminal temalı canlı piyasa dashboard’u.
- `runtime_service.py` ve `decision_engine.py` — Yük simülasyonu ve karar motoru.
- `test_api_endpoints.py` ve `test_market_data.py` — API ve piyasa verisi testleri.
- `README.md` — Kurulum, çalıştırma ve API bilgileri.

## Doğrulama ve sınırlar

- Birim ve API testleri çalıştırıldı: **13 test başarılı**.
- Binance public feed, korumalı API erişimi ve dashboard akışı canlı olarak
  doğrulandı.
- Piyasa analizi yatırım tavsiyesi değildir ve “en doğru karar” garantisi
  vermez. Kripto fiyatları değişkendir; karar vermeden önce veriyi ve riskleri
  bağımsız olarak değerlendirin.
- Uygulamada otomatik alım-satım veya gerçek borsa emir entegrasyonu yoktur.
