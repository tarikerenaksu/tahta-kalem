<p align="center">
  <img src="tahta_kalem/assets/ui/tahta-kalem-128.png" alt="TahtaKalem Logo" width="96" />
</p>

# TahtaKalem — Açık Kaynak Linux / Pardus Etkileşimli Tahta Kalemi (PyQt6)

**TahtaKalem**, Pardus ETAP, Debian, Ubuntu, Raspberry Pi OS (`labwc` / XWayland), Fedora ve Arch gibi Linux dağıtımları için PyQt6 ile sıfırdan geliştirilmiş, **tamamen özgün, telifsiz ve MIT lisanslı** bir etkileşimli tahta ekran çizim uygulamasıdır.

> **100% Özgün ve Açık Kaynak:**  
> Uygulamanın tüm kaynak kodu, logosu, 132 arayüz ikonu, 26 adet 1920×1080 arka plan sayfası ve 41 adet şeffaf eğitim görseli doğrudan depo içindeki `scripts/generate_ui_assets.py` ve `scripts/generate_content_assets.py` betikleriyle matematiksel vektör çizimi kullanılarak üretilmiştir. Herhangi bir üçüncü parti veya tescilli görsel/kod içermez.

## Ekran Görüntüleri

| Kalem Menüsü, Koordinat Sistemi ve Açıölçer | Yeşil Tahta, Şekiller ve 3B Cisimler |
| :---: | :---: |
| ![Kalem Menüsü ve Koordinat Sistemi](docs/screenshots/01-kalem-ve-koordinat.png) | ![Yeşil Tahta ve Şekiller](docs/screenshots/02-yesil-tahta-ve-sekiller.png) |

| Ayarlar — Hızlı Erişim (Çift Parmak Hareketi) | Ayarlar — TahtaKalem |
| :---: | :---: |
| ![Ayarlar Hızlı Erişim](docs/screenshots/03-ayarlar-hizli-erisim.png) | ![Ayarlar Logo](docs/screenshots/04-ayarlar-logo.png) |

## Özellikler

- **3 Kalem Türü ve 6 Boyut:**
  - **Tahta Kalemi (Marker):** Yuvarlak uç (`1..22 px`)
  - **Kesik Uçlu Kalem (Stylograph):** 45° eğimli gerçek kaligrafik elips uç (`0.75×2.25 .. 8×35 px`)
  - **Fosforlu Kalem (Highlighter):** Yarı saydam dikdörtgen vurgulayıcı (`5×10 .. 30×60 px`, üst üste kararma yapmaz)
- **Otomatik Eğri Düzeltme:** El çizimindeki titremeleri yumuşatan RDP + Laplacian + Catmull-Rom kübik spline düzeltmesi
- **Dinamik Renkli Uç İmleci:** Seçili kalem türü, renk, boyut ve 45° kaligrafi eğimine göre anlık güncellenen renkli uç imleci
- **Renk Paleti & 24'lü Renk Kartelası:** Her kalem türüne özel 6 hazır renk + 24 renkli özel kartela + **Kalemsiz (Tıklama Geçirgen)** modu
- **4 Boyutlu Silgi (170° Eğimli) & Noktasal Silme:** Çizgileri ve şekilleri yerel olarak bölen akıcı silgi + canlı silgi önizlemesi
- **6 Geometrik Şekil:** Düz çizgi, Kesikli çizgi, Ok, Dikdörtgen, Elips, 2 adımlı Üçgen (iptal destekli)
- **Beyaz Tahta / Perde & Spot Maskesi:** Tek tıkla tam beyaz tahta veya sürükleyerek spot penceresi açma
- **26 Özgün Arka Plan Sayfası (`Arka Plan Sayfaları/`):** Beyaz, Siyah, Yeşil Tahta, Kareli, Çizgili, Güzel Yazı, Milimetrik, Koordinat Sistemi, Noktalı, İzometrik Noktalı, Müzik Dizeği, Renkli sayfalar + özel görsel yükleme
- **41 Özgün Eğitim Görseli (`Görseller/`):** Geometrik Şekiller, Üç Boyutlu Cisimler (Küp, Silindir, Koni, Küre, Piramit), Matematik ve Ölçme (Koordinat Düzlemi, Sayı Doğrusu, Birim Çember, Açıölçer/İletki, 15 cm Cetvel, 30-60-90 Gönye, Venn Şemaları, Boş Saat, Kesir Çemberleri), Fen ve Grafikler (Sütun Grafiği, Tablolar, Pusula, Termometre, Optik Mercek) ve İşaretler — yerleştirme, taşıma, ölçekleme, döndürme ve sağ tıklayarak yeniden seçme
- **Çok Katmanlı Geri Al / Yinele (Undo / Redo):** Çizimler, toplu silmeler, perde, arka plan sayfaları, görseller ve "Tahtayı Temizle" için tek adımlı geri al / yinele
- **Sık Kullanılanlar (46 Komut):** Alt menülerden uzun basma veya sağ tıklama ile ana menüye ekleme/kaldırma ve kalıcı kaydetme
- **Hızlı Erişim Hareketleri & Kenar Okları:** Çift parmakla veya sağ tık sürükleyerek 4 yönlü radyal menü + kısa çekmeyle araç çubuğunu çağırma + fırlatma fiziği ve alt köşe çağırma okları
- **8 Sekmeli Animasyonlu Ayarlar & Linux XDG Entegrasyonu:** `~/.config/tahta-kalem/settings.json` ve `~/.config/autostart/tahta-kalem.desktop`, `libXfixes` sıfır titreşimli tıklama geçirgenliği ve tek örnek koruması

## Kurulum (Pardus / Debian / Ubuntu / Raspberry Pi OS)

### Yöntem 1: Hazır `.deb` Paketi ile (Önerilen)

[Releases](https://github.com/tarikerenaksu/tahta-kalem/releases/latest) sayfasından `tahta-kalem_1.0.0_all.deb` paketini indirip kurun:

```bash
sudo apt install ./tahta-kalem_1.0.0_all.deb
```

Veya kaynaktan `.deb` paketini kendiniz derleyin:

```bash
python3 packaging/build_deb.py
sudo apt install ./dist/tahta-kalem_1.0.0_all.deb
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

## Varlıkları Sıfırdan Yeniden Üretme

Tüm görseller ve ikonlar istenildiğinde sıfırdan yeniden üretilebilir:

```bash
python3 scripts/generate_ui_assets.py
python3 scripts/generate_content_assets.py
```

## Testleri Çalıştırma

```bash
pytest -v
```

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
