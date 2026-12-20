# ÇDTP – İki Tekerlekli Ev İçi Hasta Destek Robotu
**Ekip genel bakış ve başlangıç planı (taslak, toplantıda tartışmak için)**
YTÜ EEF · 2026-2027 Güz

---

## 1. Ne yapıyoruz?

Kendi dengesini aktif olarak sağlayan iki tekerlekli bir robot yapıyoruz. Robotun görevi şu sırayla ilerliyor:
1. Üzerinde bir **ilaç kutusu** taşıyarak dengede durur.
2. **Giyilebilir eldivenden** gelen kablosuz komutlarla (ileri, geri, sol, sağ, dur) hedefe gider.
3. Görev bitince **şarj istasyonunu IR ile kendisi bulur**, yerleşir ve **şarj kendiliğinden başlar**.
4. Sabit duran bir **akıllı telefon** görevi kamerayla izler, ölçer ve **geçti/kaldı raporu** üretir.

**Ana ilke:** Yöntem değil sonuç puanlanır. Pahalı donanım, marka ya da görünüş puan getirmez.

---

## 2. Değişmez kurallar

- Robot **yalnız iki teker** üzerinde durur. Üçüncü teker, ayak ya da zemine değen bir destek kullanılamaz.
- **Denge aktif olmalı.** Motorlar enerjisizken robot ±10°'den bırakıldığında 5 s içinde kendiliğinden dik **durmamalı**.
- Ana besleme **en fazla 24 V DC** olabilir. Robot kendi bataryasıyla çalışır.
- **Zorunlu güvenlik öğeleri:** erişilebilir acil durdurma, BMS'li lityum paket, motor hattında sigorta.
- **Hazır denge robotu kiti yasak.** Genel amaçlı kart, sensör ve motor kullanmak serbest.
- **Şarj:** kimse elle kablo takamaz ya da robotu elle istasyona koyamaz. Şarj LED'i **donanımsal CHG/STAT sinyaliyle** yanmalı, yazılımla yakılamaz.
- **Kutu:** kapalı ve kırılmaz olmalı. Görev boyunca robotta sabit kalmalı, ama gövdeye monte edilmemeli.
- Final değerlendirmesi başladıktan sonra **firmware, parametre, mekanik ve kablolama değiştirilemez.**

---

## 3. Puanlama (100 puan)

Puanlama 5 ölçüt × 4 alt test × 5 puan şeklinde. Her alt test ya **geçti = 5** ya **kaldı = 0** alır, ara puan yoktur.

| Ölçüt | Alt testler |
|---|---|
| **Ö1 Denge ve hareket** | 30 s statik denge · 1 m ileri + 3 s dur · 1 m geri + 3 s dur · ±10°'den 10 s içinde toparlanma |
| **Ö2 Eldiven** | İleri 0,5 m · Geri 0,5 m · Sola 90° · Sağa 90°. Her birinin ardından dur komutu gelir, robot 2 s içinde tepki vermeli. |
| **Ö3 Otomatik şarj** | İstasyonu algılayıp yönelme · Otonom yerleşme · 5 s içinde şarjın başlaması ve LED'in yanması · Robot çekilince 2 s içinde LED'in sönmesi, geri gelince 5 s içinde yanması |
| **Ö4 Mobil uygulama** | 1 Hz şarj ve eğim verisi · Kameradan hareket ve yön tespiti · Otomatik değerlendirme · Değiştirilemez rapor |
| **Ö5 Bütünleşik görev** | Baştan sona tam görev, **4 kez** |

Testlerde şunlardan biri olursa ilgili alt test kalır:
- Kutu düşerse
- Teker dışında bir parça zemine değerse
- Robota dokunulursa

> ⚠️ **Ö5 en kritik ölçüt.** Her modül tek tek çalışsa bile entegrasyon güvenilir değilse 20 puan gider. Erken ve sık entegrasyon şart.

---

## 4. Önerilen rol dağılımı

| Bölüm | Modül | Ana sorumluluk |
|---|---|---|
| **Kontrol ve Otomasyon** | A + C (yaklaşma) | Durum kestirimi, denge kontrolcüsü, ileri/geri/dönüş, yükle kararlılık, IR ile istasyona yaklaşma ve durma |
| **Elektrik** | C | Batarya/BMS/sigorta/acil stop, güç dağıtımı, şarj devresi, istasyon güç katı, temas pedleri, CHG/STAT LED |
| **Elektronik ve Haberleşme** | B (donanım) | Eldiven elektroniği, eldiven→robot kablosuz bağlantı, robot tarafı alıcı, haberleşme güvenilirliği |
| **Biyomedikal** | B (sinyal) | IMU/EMG seçimi ve yerleşimi, kalibrasyon, jestleri 5 komuta çevirme, ergonomi ve güvenlik |
| **Bilgisayar** | D | Mobil değerlendirme uygulaması, robotla iletişim, kamera ile takip, raporlama |

Bu dağılım bir öneri. Ekip olarak düzenleyebiliriz. Raporda **her kişinin somut katkısı** görünmeli.

---

## 5. Sistem mimarisi (öneri)

```
 Eldiven (MCU + IMU/EMG)
          │  Kablosuz komut (ör. ESP-NOW)
          ▼
 Robot MCU (ör. ESP32) ─── IR alıcılar ◄── Şarj istasyonu (IR verici + şarj devresi + LED)
          │  BLE telemetri, 1 Hz (batarya, eğim, şarj durumu, robot durumu)
          ▼
 Mobil uygulama (telefon kamerası ile takip + rapor)
```

### Robot yazılımında ortak durum makinesi (öneri)
`BEKLE → MANUEL (eldiven) → DOCKING (otonom) → ŞARJDA`, ayrıca `HATA`

### Ekipler arası net olması gerekenler
- Eldiven→robot **komut paketi formatı** (Elektronik + Biyomedikal + Kontrol)
- Robot→telefon **telemetri paketi formatı** (Bilgisayar + Kontrol). Ayrı bir arayüz dokümanında paylaşılacak.
- **Batarya yüzdesi** nasıl ölçülecek? Gerilim bölücü + ADC olabilir. (Elektrik)
- **CHG/STAT sinyali** LED'e ek olarak robot MCU'sunda bir girişe de bağlanacak, böylece uygulamaya bildirilebilecek. (Elektrik)
- İstasyonun mekanik **dock/yaslanma yuvası** tasarımı. (Kontrol + Elektrik)

---

## 6. Önerilen malzeme listesi

Marka zorunluluğu yok. Bu liste bir başlangıç önerisi.

| Grup | Öneri |
|---|---|
| Robot MCU | ESP32-WROOM-32 DevKit (BLE + WiFi dahili) |
| IMU | MPU6050 (GY-521) veya BNO055 |
| Motor | 2 × JGB37-520 12V enkoderli redüktörlü motor |
| Motor sürücü | TB6612FNG veya Cytron MDD3A (L298N önerilmez, verimsiz) |
| Teker | 65–85 mm teker + motor miline uygun kaplin |
| Batarya | 3S 18650 Li-ion paket + 3S BMS |
| Güç | Buck regülatör (LM2596 / MP1584), sigorta + yuva, acil stop butonu, XT60 konnektör |
| Şarj istasyonu | CHG/STAT çıkışlı şarj modülü (ör. CN3722), pogo pin/yaylı kontak, mıknatıs, istasyon adaptörü |
| IR | İstasyonda 940 nm IR LED (38 kHz), robotta 2–3 × TSOP38238 / VS1838B |
| Eldiven | ESP32-C3 SuperMini + MPU6050/MPU9250 (opsiyonel EMG: MyoWare 2.0) + 1S LiPo + TP4056 |
| Şasi | 3B baskı veya pleksi/MDF katlar, M3 aralayıcılar, kutu taşıyıcı |
| Mobil | Android telefon + tripod |

**Nereden alınır:**
- Robotistan, Direnc.net, Robolink Market, Motorobit, Samm Market
- Entegreler için Özdisan / Komponentci
- AliExpress daha ucuz ama 2–4 hafta sürüyor. Kritik parçaları yurt içinden alalım.

**Bütçe:** hedef ~9.500 TL (aralık 6.150–13.400 TL). İstenirse Raspberry Pi hibe ediliyor, ama kullanımı zorunlu değil.

---

## 7. Takvim (öneri)

| Hafta | İş |
|---|---|
| 1–2 | Roller, sistem mimarisi, arayüz dokümanları, **parça siparişi** |
| 2–4 | Parça seçimi kesinleşir. Mekanik ve güç tasarımı, eldiven ve uygulama iskeleti. |
| 4–7 | İlk aktif denge. Şarj istasyonu ve eldiven prototipleri. |
| 7–10 | Hareket kontrolü, eldiven komutları, mobil takip ve ölçüm |
| 10–12 | Kutu taşıma, istasyona yerleşme, bütünleşik görev |
| 12–13 | Rubriğe göre prova, hata giderme. **12. haftada kod ve parametreler dondurulur.** |
| Final | Canlı 5×20 değerlendirme + ekip sunumu |

---

## 8. En büyük riskler

1. **Kutu yüklüyken denge.** Kutu ağırlık merkezini yükseltir, bu yüzden denge testleri baştan kutuyla yapılmalı.
2. **Dengede duran robotu istasyona yerleştirmek.** İstasyonda robotun yaslanacağı bir yuva tasarlamak işi çok kolaylaştırır. Şartname buna izin veriyor.
3. **4/4 tekrarlanabilirlik (Ö5).** Bir kez çalışması yetmez, art arda 4 kez çalışmalı.
4. **Parça gecikmesi.** Sipariş erken verilmeli.
5. **Li-ion güvenliği.** BMS, sigorta ve acil stop baştan kurulmalı.

---
