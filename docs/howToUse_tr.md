# BEDROCK nasıl kullanılır

> **BEDROCK tıbbi cihaz değildir; klinik kullanım için değildir.** Bir hastanın tedavisine ilişkin hiçbir kararda
> kullanılmamalıdır. Kullanmadan önce [`DISCLAIMER.md`](../DISCLAIMER.md)'yi okuyun.

Bu rehber, indirmeden BED değerlerinin tablosuna kadar adım adım gider. Görüntüler pencerenin Windows'taki hâlidir;
macOS ve Linux'ta pencere çerçevesi dışında aynıdır. BEDROCK'un neyi hesapladığı ve nasıl doğrulandığı
[README](../README.md)'dedir (İngilizce).

BEDROCK'un penceresi İngilizcedir; görüntüler de öyledir. Görüntülerde BEDROCK'la gelen örnek dosyalar (`examples/`)
kullanıldı; içlerindeki bütün sayılar uydurmadır. English:
[howToUse.md](howToUse.md).

1. [Kurulum](#1-kurulum)
2. [Hangi hesaplayıcı](#2-hangi-hesaplayıcı)
3. [Girdinin hazırlanması](#3-girdinin-hazırlanması)
4. [Pencere](#4-pencere)
5. [Tek atış BED'i](#5-tek-atış-bedi)
6. [Voksel BED'i](#6-voksel-bedi)
7. [Yaklaşık BED](#7-yaklaşık-bed)
8. [Neye atıf yapılır](#8-neye-atıf-yapılır)
9. [Hakkında, ve BEDROCK'un açıldığı Python](#9-hakkında-ve-bedrockun-açıldığı-python)
10. [Komut satırı](#10-komut-satırı)
11. [Bir şey ters gittiğinde](#11-bir-şey-ters-gittiğinde)

## 1. Kurulum

### 1.1 Python

[python.org](https://www.python.org/downloads/)'dan Python 3.11 ya da daha yenisini kurun (BEDROCK 3.14 ile
denendi). Kurulumun varsayılanlarını değiştirmeyin: pencerenin ihtiyaç duyduğu Tk bunların içindedir.

- **Windows:** python.org kurulumu ya da Microsoft Store'daki Python.
- **macOS:** python.org kurulumu. Homebrew Python'u da olur, `brew install python-tk` ile birlikte.
- **Linux:** dağıtımın Python 3.11 ya da yenisi, Tk ve venv paketleriyle; Debian ve Ubuntu'da:
  `sudo apt install python3-tk python3-venv`.

### 1.2 BEDROCK, tek başına ya da BEDMAP'in yanında

BEDROCK'u indirin (GitHub'da *Code*, *Download ZIP*, sonra açın; ya da `git clone`) ve klasörünü seçtiğiniz bir
klasöre koyun. BEDROCK tek başına çalışır. Gamma Knife planlarından BED haritaları hesaplayan ve her çalıştırmasını
BEDROCK'a karşı denetleyen [BEDMAP](https://github.com/wolfsWord-labs/BEDMAP)'i de kullanıyorsanız iki klasörü yan yana
koyun:

```
Programs/
  BEDROCK-main/
  BEDMAP-main/        (yalnızca BEDMAP'i kullanıyorsanız)
```

Klasör adları GitHub'ın verdiği gibi (`BEDROCK-main`, `BEDMAP-main`) kalabilir ya da `BEDROCK` ve `BEDMAP` diye
kısaltılabilir.

### 1.3 Paketler: venvCreator

BEDROCK birkaç Python paketine ihtiyaç duyar (pandas, numpy, openpyxl, xlrd ve PyYAML). `venvCreator` bunları bir
kez, BEDROCK klasörünün yanındaki `Programs/.venv` sanal ortamına kurar; yanında BEDMAP varsa ikisinin paketlerini
birden kurar:

- **Windows:** `BEDROCK-main` içindeki `venvCreator.bat`'a çift tıklayın.
- **macOS:** `venvCreator.command`'a çift tıklayın. macOS internetten gelen bir dosyayı açmayı reddederse dosyaya sağ
  tıklayıp *Aç*'ı seçin ve bir kez onaylayın.
- **Linux:** bir terminalde, `BEDROCK-main` içinde `sh venvCreator.sh`.

İlerleyişi bir pencere gösterir; bir iki dakika sürer (BEDMAP'le daha uzun) ve internet gerekir. Sonunda
`Done: ...\Programs\.venv` yazar. Paketleri güncellemek istediğinizde yeniden çalıştırın.

> **Zaten bir sanal ortamınız ya da tercih ettiğiniz bir Python mu var?** `venvCreator`'ı atlayın. Paketleri oraya
> kurun (BEDROCK klasöründe `pip install -r requirements.txt`) ve BEDROCK'u ya o ortamdan başlatın ya da o Python'u
> pencerede bir kez seçin (Hakkında, *Python for the starters*, [bölüm 9](#9-hakkında-ve-bedrockun-açıldığı-python)).

### 1.4 BEDROCK'u açmak

- **Windows:** `BEDROCK.bat`'a çift tıklayın.
- **macOS:** `BEDROCK.command`'a çift tıklayın (ilk seferde yukarıdaki gibi sağ tık, *Aç*). Onunla açılan Terminal
  penceresi küçültülebilir.
- **Linux:** ilk sefer bir terminalden, `BEDROCK-main` içinde `sh BEDROCK.sh`. BEDROCK kendini uygulamalarınız
  arasına ekleyip eklemeyeceğini sorar; *Yes* deyin, sonra hep uygulamalar listesinden ya da dock'tan açın. Dosya
  yöneticisi `BEDROCK.sh`'yi çift tıklamayla her zaman çalıştırmaz.

Başlatıcılar `Programs/.venv`'i kendileri bulur; BEDROCK klasörünün içindeki bir `.venv` ya da `venv`'i de. İlk
açılış birkaç saniye sürer.

## 2. Hangi hesaplayıcı

BEDROCK'ta üç hesaplayıcı vardır. Her biri ayrı bir programdır; pencere hangisini seçerseniz onu çalıştırır.

| hesaplayıcı | ne için | her satır bir | denklem |
|---|---|---|---|
| **Single-shot BED** (tek atış) | kesintisiz tek bir ışınlama | olgu | Millar & Canney 1993, denklem 27 |
| **Voxel BED** (voksel) | bir noktaya ulaşan atışlar, her birinin kendi dozu, süresi ve arası | atış (her nokta için bir dosya) | Millar & Canney 1993, denklem 21 |
| **Approximated BED** (yaklaşık) | bütün bir plan, yalnız toplamlarından; n izomerkezi özdeş sayar | plan | Jones & Hopewell 2019, denklem A9 |

Ayrıntılı olan voksel hesaplayıcıdır. Yaklaşık hesaplayıcıya planın reçete dozu, ışın süresi ve izomerkez sayısı
yeter; aynı özdeş atışlarda voksel hesaplayıcıdan birkaç yüzde yüksek çıkar, atışlar arasındaki aralık uzadıkça
daha çok (README, *The three modules*).

## 3. Girdinin hazırlanması

`.xlsx` (ve `.xlsm`), `.xls`, `.csv`, `.tsv` ve `.txt` çalışır. Sütunlar adlarıyla bulunur; sıraları ve tablonun üstündeki başlık satırları fark
etmez. Birkaç sayfalı bir çalışma kitabının ilk sayfası okunur.

### 3.1 Her zaman çalışan düzen

| hesaplayıcı | her satır bir | sütunlar |
|---|---|---|
| Tek atış | olgu | `CaseID`, `BeamOnTime` (dk), `Dose` (Gy); başka dozlar `Dose_2`, `Dose_3`, ... |
| Voksel | atış, veriliş sırasıyla; her nokta için bir dosya | `doseFraction` (Gy), `timeFraction` (dk), `interval` (sn) |
| Yaklaşık | plan | `PlanID`, `GKPDose` (Gy), `BeamonTime` (dk), `NumberofShots`, biliniyorsa `TotalTime` (dk) |

Başka birçok ad da anlaşılır (`PatientID`, `Beam On Time`, `gap`, ...; listelerin tamamı her hesaplayıcının
başındaki `COLUMN_ALIASES` tablosunda, birimler [`core/TERMINOLOGY.md`](../core/TERMINOLOGY.md)'de), ama bunlar her
zaman çalışır. Uzak tutulacak üç şey:

- **`BED` ya da `SFED` ile başlayan başlık olmasın.** Bu sözcükler bir sonucu işaret eder. Tek atış ve yaklaşık
  hesaplayıcılar böyle sütunları yenileriyle değiştirir; voksel hesaplayıcı böyle bir sütunu olan dosyayı önceki bir
  çıktı sayıp reddeder.
- **Tek atış dosyasında `dose` ile başlayan, ya da `d1`, `d2`, ... adlı başka bir başlık olmasın.** Böyle her sütun
  bir doz olarak değerlendirilir. Doz hızı (`DoseRate`) ya da birim sütunu tanınır ve dışarıda bırakılır.
- **Voksel dosyasında toplam ya da özet satırı olmasın.** Her atış için bir satır, başka bir şey yok.

### 3.2 Birimler

Başlık aksini söylemedikçe süreler dakika, atışlar arası aralık saniyedir: `BeamOnTime_sec`, `interval_min`,
`timeFraction_h`. Dozlar Gy'dir.

### 3.3 Örnekler

Bir tek atış dosyası, `examples/singleShotExample.xlsx` (burada doz sütununun adı `Dose_prescribed`; bu da olur):

| CaseID | BeamOnTime | Dose_prescribed | Notes |
|---|---|---|---|
| EXAMPLE-01 | 66.5 | 80 | synthetic |
| EXAMPLE-02 | 78.3 | 80 | synthetic |
| EXAMPLE-03 | 52.8 | 85 | synthetic |

Bir voksel dosyası, `examples/voxelExample/EXAMPLE-B.xlsx`: aralarında 30 sn olan üç atış; son atışta, ayırdığı bir
şey olmadığı için aralık boş:

| shot | doseFraction | timeFraction | Interval |
|---|---|---|---|
| 1 | 40 | 22.4 | 30 |
| 2 | 35 | 19.8 | 30 |
| 3 | 25 | 14.1 | |

Bir atışa yazılan aralık, başka bir değer yazılana kadar alttaki atışlara da geçer; hiç değişmeyen bir aralığı yalnızca
ilk atışa yazmak yeter. İlk yazılan aralığın üstündeki atışlar ve hiç aralık vermeyen bir dosyanın bütün atışları,
CONSTANTS altında ayarlanan varsayılan aralığı alır.

Bir yaklaşık BED dosyası, `examples/approximatedExample.xlsx`:

| PlanID | GKPDose | BeamonTime | TotalTime | NumberofShots |
|---|---|---|---|---|
| EXAMPLE-01 | 13.5 | 15.8 | 16.8 | 11 |
| EXAMPLE-02 | 14.4 | 12.9 | 14.5 | 17 |
| EXAMPLE-03 | 11.1 | 28.0 | 29.5 | 16 |

## 4. Pencere

![Açıldığı hâliyle pencere](images/start.png)

Yukarıdan aşağıya:

1. **Başlık.** Sürüm, sağda da sonuçların birimi: varsayılan α/β 2,47'de Gy<sub>2,47</sub>. Aşağıda ayarladığınız
   α/β'yı izler. *About* [bölüm 9](#9-hakkında-ve-bedrockun-açıldığı-python)'u açar.
2. **CALCULATOR.** Üçünden birini seçin ([bölüm 2](#2-hangi-hesaplayıcı)). Değiştirmek dosyaları ve çıktıyı
   temizler, çünkü her hesaplayıcı başka türden bir dosya bekler.
3. **FILES.**
   - *Input*: tek bir dosya için *File...*; her nokta için bir dosya tutan bir klasör için *Folder...* (yalnız
     voksel).
   - *Shot lists* (yalnız yaklaşık, isteğe bağlı): planların atışlarını tutan bir klasör için *Folder...*
     ([bölüm 7](#7-yaklaşık-bed)).
   - *Output*: sizin için, girdinin yanına doldurulur (`..._with_BED.xlsx`, voksel klasöründe `..._results.xlsx`).
     *Save as...* başka bir yere koyar; `.csv` ya da `.tsv` ile biten bir çıktı adı tablo yerine metin yazar,
     ondalık ayırıcı noktadır. BEDROCK'un eklediği sütun adları geçerli SPSS değişken adlarıdır (`BED_Gy2p47`: `p`
     ondalık nokta yerine), dosya SPSS'te olduğu gibi açılır. Tablo çıktısının ikinci sayfası, *About*, sonuçların
     yalnız araştırma amaçlı olduğunu yazar.
4. **CONSTANTS.** α/β, bölüşme katsayısı *c*, hızlı ve yavaş onarım yarı ömürleri (saat); voksel ve yaklaşık
   hesaplayıcılarda bir de dosyanın vermediği yerde kullanılan atışlar arası varsayılan aralık (saniye; bölüm 3).
   Değerler `core/bedrockConfig.yaml`'dan gelir; **burada yapılan değişiklik yalnızca bu çalıştırmaya uygulanır**. Kalıcı
   olarak değiştirmek için o dosyayı düzenleyin (README, *Constants*).
5. **OUTPUT.** Hesaplayıcının yazdıkları: çalıştırdığı komutun kendisi, geçerli sabitler, tanıdığı sütunlar,
   sonuçlar ve neye atıf yapılacağı.
6. **Düğmeler.** *Run* hesabı başlatır; yanındaki nokta çalışırken mavi, bitince yeşil, durursa kırmızı olur. *Copy
   citation* ve *Copy output* panoya kopyalar; *Open folder* çıktı dosyasının klasörünü açar.

## 5. Tek atış BED'i

![Bir tek atış çalıştırması](images/singleShot.png)

1. *Single-shot BED*'i seçin.
2. *File...*: olgu dosyanız (burada `examples/singleShotExample.xlsx`).
3. *Run*.

Önce *Detected variables* ve *Detected doses* satırlarına bakın: hangi sütunun ne diye alındığını söylerler. Çıktı,
her doz sütunu için iki sütun eklenmiş tablonuzdur: BED, `BED_<doz sütunu>_Gy2p47`, ve tek fraksiyon eşdeğer doz,
`SFED_<doz sütunu>_Gy_ab2p47`, yani bir anda verilse aynı BED'i verecek fiziksel doz, Gy cinsinden (README,
*Constants*):

| CaseID | BeamOnTime | Dose_prescribed | Notes | BED_Dose_prescribed_Gy2p47 | SFED_Dose_prescribed_Gy_ab2p47 |
|---|---|---|---|---|---|
| EXAMPLE-01 | 66.5 | 80 | synthetic | 1713.05 | 63.82 |
| EXAMPLE-02 | 78.3 | 80 | synthetic | 1635.98 | 62.34 |
| EXAMPLE-03 | 52.8 | 85 | synthetic | 2050.83 | 69.95 |

Kendi çıktısı üzerinde yeniden çalıştırmak ikinci bir BED ve SFED sütunu eklemez, eskilerini değiştirir.

## 6. Voksel BED'i

![Bir voksel çalıştırması](images/voxel.png)

1. *Voxel BED*'i seçin.
2. *Folder...*: her nokta için bir dosya tutan klasör (burada `examples/voxelExample`); tek bir dosya için *File...*.
3. *Run*.

Çıktı her dosya için doz, ışın süresi ve aralık olarak hangi sütunların alındığını gösterir. Sonuçlar için aşağı
kaydırın; her dosya bir satırdır:

![Voksel sonuçları](images/voxelResults.png)

| recordId | shotCount | totalDose | totalBeamOnTimeHours | BED_Gy2p47 | SFED_Gy_ab2p47 |
|---|---|---|---|---|---|
| EXAMPLE-A | 2 | 100.2 | 2.0467 | 2472.48 | 76.92 |
| EXAMPLE-B | 3 | 100.0 | 0.9383 | 2757.29 | 81.30 |
| EXAMPLE-C | 2 | 100.0 | 1.5167 | 2089.86 | 70.62 |

`recordId` dosyanın adıdır. Hesaplanamayan bir dosya sebebiyle birlikte adlandırılır, diğerleri yine de
hesaplanır; örneğin sayı olmayan bir doz, dozsuz bir ışın süresi ya da bir toplam satırı o dosyayı satır numarasıyla
durdurur.

## 7. Yaklaşık BED

![Bir yaklaşık BED çalıştırması](images/approximated.png)

1. *Approximated BED*'i seçin.
2. *File...*: plan dosyanız (burada `examples/approximatedExample.xlsx`).
3. *Run*.

Çıktı, denklemin kullandığı büyüklükler, BED ve SFED eklenmiş tablonuzdur:

| PlanID | GKPDose | BeamonTime | TotalTime | NumberofShots | totalTimeUsedHours | doseFraction | timeFractionHours | BED_Gy2p47 | SFED_Gy_ab2p47 |
|---|---|---|---|---|---|---|---|---|---|
| EXAMPLE-01 | 13.5 | 15.8 | 16.8 | 11 | 0.2800 | 1.2273 | 0.0239 | 77.11 | 12.62 |
| EXAMPLE-02 | 14.4 | 12.9 | 14.5 | 17 | 0.2417 | 0.8471 | 0.0126 | 87.78 | 13.54 |
| EXAMPLE-03 | 11.1 | 28.0 | 29.5 | 16 | 0.4917 | 0.6938 | 0.0292 | 50.23 | 9.97 |

`TotalTime` sütunu yoksa toplam süre, ışın süresinden ve izomerkezler arası varsayılan aralıktan yeniden kurulur.
Eksik ya da negatif bir değeri olan, ya da izomerkez sayısı tam sayı olmayan bir satır boş bırakılır; sonuçların
üstünde bir uyarı çıkar.

**Planların atışlarıyla.** A9 izomerkezleri özdeş sayar. Her planın atışlarını da verirseniz, plan raporunun
verdikleriyle ikinci kez hesaplanır: etkin bir izomerkez sayısı ve her onarım bileşeni için etkin bir süre (README,
*The three modules*). Bu, BEDROCK'un yeni geliştirilen, hâlâ geliştirilmekte olan ve henüz yayımlanmamış bir
yöntemidir. Her plan için bir dosya tutan bir klasör hazırlayın; dosyanın adı planın `PlanID`'si
(`EXAMPLE-01.xlsx`), her atış bir satır: `doseContribution`, atışın referans noktasına dozu (Gy), ve `timeFraction`,
atışın ışın süresi (dakika). O klasörü *Shot lists*'te seçin (burada `examples/approximatedShots`). Düz A9'un yanına
beş sütun eklenir: `nEff`, hızlı ve yavaş onarım bileşenlerinin etkin süreleri (saat), ve SFED'iyle birlikte
`BED_nEff_Gy2p47`:

| PlanID | ... | BED_Gy2p47 | nEff | BED_nEff_Gy2p47 | SFED_nEff_Gy_ab2p47 |
|---|---|---|---|---|---|
| EXAMPLE-01 | ... | 77.11 | 6.17 | 77.83 | 12.69 |
| EXAMPLE-02 | ... | 87.78 | 10.61 | 88.14 | 13.57 |
| EXAMPLE-03 | ... | 50.23 | 10.63 | 50.54 | 10.01 |

Dosyası olmayan bir plan yalnız düz A9'u alır; çalıştırma bunların hangi planlar olduğunu yazar.

## 8. Neye atıf yapılır

Her çalıştırmanın sonunda çıktı, o çalıştırma için neye atıf yapılacağını numaralı olarak sıralar: hesaplayıcının yönteminin
kullanıldığı çalışma, denklemin makalesi, yazılım ve varsayılan sabitler kullanıldıysa onların geldiği makale (Pop ve ark. 2000).
*Copy citation*
tam olarak bu bloğu kopyalar. Bir BED yalnızca aynı dört sabitle elde edilmiş bir BED ile karşılaştırılabilir;
sabitleri sonuçlarınızla birlikte bildirin (çıktı en üstte yazar).

## 9. Hakkında, ve BEDROCK'un açıldığı Python

![Hakkında](images/about.png)

*About* sürümü, lisansı ve kaynakları gösterir; bir de iki ayarı:

- **Python for the starters.** `BEDROCK.bat`, `BEDROCK.command`, `BEDROCK.sh` ve Linux'taki uygulama girişinin
  pencereyi hangi Python'la açacağı. Normalde bir şey seçmek gerekmez: `Programs/.venv`'i ya da BEDROCK
  klasöründeki bir `.venv`'i bulurlar. Paketleriniz başka bir yerdeki bir sanal ortamdaysa, BEDROCK'u bir kez o ortam
  etkinken bir terminalden açın (`source /ortamın/yolu/bin/activate`, sonra `sh BEDROCK.sh`; Windows'ta
  `C:\ortamın\yolu\Scripts\activate`, sonra `BEDROCK.bat`) ve **Use this one**'a basın. *Choose...* bir Python
  dosyasını doğrudan seçer ve BEDROCK'un ihtiyaç duyduğu bir paket eksikse uyarır; *Clear* kendiliğinden aramaya
  döner.
- **Linux: list BEDROCK among the applications (dock icon).** Yalnızca Linux'ta görünür. İlk açılıştaki sorunun
  ayarladığı şeydir; uygulama girişini eklemek ya da kaldırmak için işaretleyin ya da işareti kaldırın.

## 10. Komut satırı

Pencere yalnızca hesaplayıcıları çalıştırır; onlar pencere olmadan da, BEDROCK klasöründe bir terminalden, ortamın
Python'uyla çalıştırılabilir:

```bash
python core/bedrockSingleShot.py --input cases.xlsx
python core/bedrockVoxel.py --input ./voxelFolder --output results.xlsx
python core/bedrockApproximatedBed.py --input plans.xlsx --alphaBetaRatio 3
```

`--help` her seçeneği listeler. Komut satırında verilen sabitler o çalıştırmaya uygulanır; birimler de ayarlanabilir
(`--beamOnTimeUnit seconds`). Penceredeki *OUTPUT* kutusunun ilk satırı, penceredeki bir çalıştırmanın karşılığı olan
komutu gösterir.

## 11. Bir şey ters gittiğinde

| ne görüyorsunuz | ne yapmalı |
|---|---|
| Başlatıcı hemen kapanıyor ya da Python bulunamadı diyor | Python'u kurun ([1.1](#11-python)), `venvCreator`'ı çalıştırın ([1.3](#13-paketler-venvcreator)), sonra yeniden deneyin. |
| *The calculators need pandas, numpy and openpyxl* | Paketler pencerenin açıldığı Python'da yok: `venvCreator`'ı çalıştırın ya da ortamınızın Python'unu seçin ([bölüm 9](#9-hakkında-ve-bedrockun-açıldığı-python)). |
| *this Python has no tkinter* | Windows ve macOS: Python'u python.org'dan varsayılanlarla yeniden kurun. Linux: `sudo apt install python3-tk` (Fedora: `sudo dnf install python3-tkinter`). |
| *PyYAML is not installed* | `venvCreator`'ı çalıştırın ya da `pip install PyYAML`. |
| `venvCreator` *The packages could not be installed* diyerek duruyor (Windows'ta çoğu zaman *WinError 10013*) | Güvenlik programınız ya da ağ veya sistem yöneticiniz, bir betikten (`.bat`) başlatılan programların internete çıkmasına izin vermiyor olabilir. O zaman paketleri `Programs` içinde PowerShell'den ya da Komut İstemi'nden elle kurun: `py -3 -m venv .venv`, sonra `.venv\Scripts\python -m pip install -r BEDROCK-main\requirements.txt` (yanında BEDMAP varsa `-r BEDMAP-main\requirements.txt` de ekleyin). macOS ve Linux'ta `Programs` içinde bir terminalde: `python3 -m venv .venv`, sonra `.venv/bin/python -m pip install -r BEDROCK-main/requirements.txt`. |
| *could not locate [...] among the headers* | Sütunları [3.1](#31-her-zaman-çalışan-düzen)'deki gibi adlandırın; mesaj gördüğü başlıkları sıralar. |
| *this looks like a results file* | Klasörde önceki bir çalıştırmanın çıktısı var (`BED` ile başlayan bir sütun); onu girdi klasörünün dışına taşıyın. |
| *a dose that is not a number in row ...*, *a total or sum in row ...* | Voksel dosyasının o satırını düzeltin: doz sütununda yalnız sayı, her atış için bir satır. |
| *has plan-level columns* | Voksel klasöründe bir satırı bir plan olan bir dosya var (izomerkez sayısı, toplam süre) ve satırları atış olarak hesaplandı. Plan dosyasıysa klasörden çıkarın ve yaklaşık hesaplayıcıyla çalıştırın. |
| *cannot be written* | Çıktı dosyası bir tablo programında açık; kapatıp yeniden *Run*'a basın. |
| Bir sonuç satırı boş, üstünde bir *Warning* var | O satırda kullanılabilir bir değer yok (eksik, negatif ya da kesirli izomerkez sayısı); uyarı hangisi olduğunu söyler. |
| macOS: *açılamıyor, çünkü kimliği belirlenmiş bir geliştiriciden değil* | Dosyaya sağ tıklayın, *Aç*, bir kez onaylayın. |
| Linux: `BEDROCK.sh`'ye çift tıklamak onu metin düzenleyicide açıyor | BEDROCK'u uygulamalar listesinden ya da bir terminalden açın ([1.4](#14-bedrocku-açmak)). |
| Pencere Gy<sub>2.47</sub>'den başka bir birim gösteriyor | α/β, *CONSTANTS*'ta ya da `core/bedrockConfig.yaml`'da 2.47 değil. |
