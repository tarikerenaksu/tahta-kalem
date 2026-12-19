<p align="center">
  <img src="tahta_kalem/assets/ui/tahta-kalem-128.png" alt="TahtaKalem Logo" width="96" />
</p>

# TahtaKalem v2.0 — Açık Kaynak Linux / Pardus Etkileşimli Tahta Kalemi (PyQt6)

**TahtaKalem**, Pardus ETAP, Debian, Ubuntu, Raspberry Pi OS (`labwc` / XWayland), Fedora ve Arch gibi Linux dağıtımları için PyQt6 ile sıfırdan geliştirilmiş, **tamamen özgün, telifsiz ve MIT lisanslı** yeni nesil etkileşimli tahta ekran çizim uygulamasıdır.

> **100% Özgün, Sıfır Telif Riski, MIT Lisansı:**  
> Uygulamanın tüm kaynak kodu, logosu, 132 arayüz ikonu, 16 adet 4K vektörel arka planı ve 41 adet şeffaf eğitim görseli doğrudan depo içindeki Python kodlarıyla matematiksel vektör çizimi kullanılarak üretilmiştir. Hiçbir harici pip paketi veya tescilli görsel/kod içermez; tek `.deb` paketi yalnızca **~945 KB**'dır.

## Ekran Görüntüleri

| v2.0 Etkileşimli Araçlar (Cetvel, İletki, Pergel, Sayaç, Lazer, Akıllı Şekil) | v2.0 QR Kod ile Yerel Ağdan PDF Paylaşımı |
| :---: | :---: |
| ![Etkileşimli Ders Araçları](docs/screenshots/05-v2-etkilesimli-araclar.png) | ![QR Kod ile Tahta Paylaşımı](docs/screenshots/06-v2-qr-paylasim.png) |

| Kalem Menüsü, Koordinat Sistemi ve Açıölçer | Yeşil Tahta, Şekiller ve 3B Cisimler |
| :---: | :---: |
| ![Kalem Menüsü ve Koordinat Sistemi](docs/screenshots/01-kalem-ve-koordinat.png) | ![Yeşil Tahta ve Şekiller](docs/screenshots/02-yesil-tahta-ve-sekiller.png) |

| Ayarlar — Hızlı Erişim (Çift Parmak Hareketi) | Ayarlar — TahtaKalem |
| :---: | :---: |
| ![Ayarlar Hızlı Erişim](docs/screenshots/03-ayarlar-hizli-erisim.png) | ![Ayarlar Logo](docs/screenshots/04-ayarlar-logo.png) |

## v2.0 Yenilikleri ve Tüm Özellikler

### Etkileşimli Ders Araçları (v2.0)
- **Çoklu Sayfa & Ders Dosyası (`.tkalem`):** Sınırsız sayfa ekleme/geçiş (`PageUp`/`PageDown`), tek tıkla **çok sayfalı PDF** ve **PNG** dışa aktarma, arka planda otomatik ders yedekleme ve Linux MIME dosya ilişkilendirmesi
- **16 Adet 4K Vektörel Arka Plan (`papers.py`):** 4K/HiDPI ekranlarda ve PDF çıktılarında sıfır piksellenmeyle anlık çizilen Kareli, Çizgili, Güzel Yazı, Milimetrik, Koordinat Sistemi, Noktalı, İzometrik, Müzik Dizeği, Beyaz/Siyah/Yeşil Tahta sayfaları + özel görsel desteği
- **Etkileşimli Cetvel, İletki ve Pergel:**
  - **Cetvel:** Sürüklenebilir, döndürülebilir (0°/45°/90° manyetik hizalama) 15 cm cetvel; üst kenarı boyunca kalemle çizince otomatik düz çizgiye oturur ve canlı `cm` uzunluğu gösterir
  - **İletki (Açıölçer):** Taşınabilir, döndürülebilir ve ölçeklenebilir 180° açıölçer
  - **Pergel:** Merkez iğnesi ve yarıçapı ayarlanabilir; kalem ucundan tutup çevirerek tahtaya gerçek çember yayı çizer
- **Akıllı Şekil Tanıma:** Elle kabaca çizilen düz çizgi, daire/elips, üçgen ve dikdörtgenleri otomatik olarak düzgün geometrik şekle dönüştürür
- **Ekran Kırpma (Soru Kesme):** Wayland (`grim`) ve X11 uyumlu ekran kırpma aracıyla PDF/tarayıcı/videodan soru kesip tahtaya taşınabilir/döndürülebilir görsel olarak yapıştırır
- **Sınıf Zamanlayıcı & Lazer İşaretçi:** Geri sayım (`1/3/5/10/+1 dk`) ve kronometre içeren yüzer sayaç; 1.1 saniyede kaybolan parlak kırmızı lazer izi
- **QR Kod ile Yerel Ağdan Tahta Paylaşımı:** Harici bağımlılık gerektirmeyen saf Python QR üretici ve dahili yerel ağ sunucusu; öğrenciler telefon/tabletle QR kodu okutup tüm tahta sayfalarını tek tıkla **PDF** olarak indirebilir
- **Türkçe / İngilizce (TR/EN) Arayüz & Pardus Mağaza Metadatası:** AppStream `metainfo.xml` ve `.tkalem` MIME paketi dahil

### Temel Çizim ve Tahta Özellikleri
- **3 Kalem Türü ve 6 Boyut:** Tahta Kalemi (`1..22 px`), 45° Kesik Uçlu Kalem (`0.75×2.25 .. 8×35 px`) ve Fosforlu Kalem (`5×10 .. 30×60 px`, üst üste kararma yapmaz)
- **Dinamik Renkli Uç İmleci & Otomatik Eğri Düzeltme:** Seçili kalem rengini, kalınlığını ve açısını yansıtan anlık imleç + RDP/Catmull-Rom kübik spline yumuşatma
- **4 Boyutlu Silgi (170° Eğimli), 6 Geometrik Şekil & Beyaz Tahta / Perde Spot Maskesi**
- **41 Özgün Eğitim Görseli (`Görseller/`):** 3B cisimler, ölçme araçları, Venn şemaları, grafikler, optik mercek, pusula, saat vb.
- **46 Sık Kullanılan Komut, Çift Parmak Hızlı Erişim Hareketleri, Fırlatma Fiziği ve Kenar Okları**
- **Linux X11 `libXfixes` Sıfır Titreşimli Tıklama Geçirgenliği, XDG Otomatik Başlatma ve Tek Örnek Koruması**

## Kurulum (Pardus / Debian / Ubuntu / Raspberry Pi OS)

### Yöntem 1: Hazır `.deb` Paketi ile (Önerilen)

[Releases](https://github.com/tarikerenaksu/tahta-kalem/releases/latest) sayfasından `tahta-kalem_2.0.0_all.deb` paketini indirip kurun:

```bash
wget https://github.com/tarikerenaksu/tahta-kalem/releases/download/v2.0.0/tahta-kalem_2.0.0_all.deb
sudo apt install ./tahta-kalem_2.0.0_all.deb
```

Veya kaynaktan `.deb` paketini kendiniz derleyin:

```bash
python3 packaging/build_deb.py
sudo apt install ./dist/tahta-kalem_2.0.0_all.deb
```

### Yöntem 2: Kurulum Betiği ile (Tüm Linux Dağıtımları)

```bash
chmod +x packaging/install.sh
./packaging/install.sh
```

### Yöntem 3: Doğrudan Python ile Çalıştırma

```bash
pip install PyQt6
python3 -m tahta_kalem
```

## Testleri Çalıştırma

```bash
pytest -v
```

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
