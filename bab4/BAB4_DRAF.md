# BAB 4 EKSPERIMEN DAN ANALISIS

## 4.1 Parameter Eksperimen

Eksperimen terdiri atas lima skenario (SK-1 sampai SK-5). Parameter tiap skenario dirangkum pada Tabel 4.1. Konfigurasi pelatihan (*optimizer*, jadwal laju belajar, dan *early stopping*) dijelaskan pada Subbab 3.6.3 dan tidak diulang pada bab ini.

| Skenario | Parameter | Nilai |
|:---------|:----------|:------|
| SK-1 | Konfigurasi | 5 konfigurasi (Tabel 3.6) |
| SK-1 | *Seed* | 42, 123, 2024 (total 15 *run*) |
| SK-1 | Ukuran masukan, ambang biner | 256 × 256 piksel, 0,5 |
| SK-2a, SK-2b | Model | *Seed* 2024 (utama) dan rata-rata tiga *seed* |
| SK-2a, SK-2b | Ambang status tren | PAC ±5,0% dan ΔA ±1,0 pp (mode relatif); PAC ±5,0% (mode terkalibrasi) |
| SK-2a, SK-2b | Kelompok $A_0$ rendah | $A_0$ acuan `< 1%` dianalisis terpisah |
| SK-2c | Faktor skala $k$ | 0,7 sampai 1,3 (interval 0,1) terhadap *centroid* masker acuan |
| SK-2c | *Padding* / pemotongan | Refleksi pada $k < 1$; citra terpotong tepi dikeluarkan pada $k > 1$ |
| SK-2d | Faktor skala $k$ | 0,8; 0,9; 1,1; 1,2 (hanya kunjungan kedua) |
| SK-2d | Galat klik | $\sigma = 1$ dan $2$ piksel, 1.000 pengulangan, *seed* 2024 |

Tabel 4.1 Parameter eksperimen per skenario

Selain persamaan pada Bab 3, evaluasi memakai tiga ukuran tambahan. Galat luas bertanda (bias) dihitung dengan Persamaan 4.1.

$$\text{SRE} = \frac{A_{\text{pred}} - A_{\text{gt}}}{A_{\text{gt}}} \times 100\% \qquad (4.1)$$

Galat PAC adalah selisih antara PAC dari masker prediksi dan PAC dari masker acuan, dinyatakan dalam poin persentase (pp) pada Persamaan 4.2.

$$\Delta\text{PAC} = \text{PAC}_{\text{AI}} - \text{PAC}_{\text{GT}} \qquad (4.2)$$

Pada SK-2c dan SK-2d, perubahan jarak pemotretan pada kunjungan lanjutan dengan faktor skala linear $k$ mengubah luas piksel luka menjadi $k^2 \times A_t$. PAC yang diharapkan secara geometri dinyatakan pada Persamaan 4.3, yang merupakan bentuk umum Persamaan 3.13 untuk luka yang luas fisiknya berubah.

$$\text{PAC}(k) = \frac{A_0 - k^2 \times A_t}{A_0} \times 100\% \qquad (4.3)$$

Uji statistik pada SK-1 memakai uji *Wilcoxon signed-rank* berpasangan dua sisi (*two-sided*) pada selisih *Dice* per citra (rata-rata tiga *seed*, $N = 27$) dengan $\alpha = 0,05$. Karena terdapat empat perbandingan, batas koreksi Bonferroni $0,0125$ dilaporkan sebagai pembanding. Simpangan baku antar-*seed* memakai simpangan baku sampel ($\text{ddof} = 1$).

---

## 4.2 Karakteristik Data

Data uji terdiri atas 27 citra dari 8 pasien (*Patient_10*, *15*, *16*, *17*, *18*, *22*, *23*, dan *25*) dari *dataset* LUTSeg [8] yang tidak dipakai pada pelatihan maupun pemilihan *checkpoint*. Tiap pasien memiliki satu citra pertama sebagai *baseline* ($A_0$), sehingga terbentuk 19 pasangan kunjungan lanjutan. Karakteristik subset uji dirangkum pada Tabel 4.2.

| Pasien | Jumlah Citra | Pasangan | Rentang Luas Acuan (% Citra) | Penggaris pada Kunjungan |
|:-------|:------------:|:--------:|:----------------------------:|:------------------------|
| *Patient_10* | 6 | 5 | 1,31-27,12 | 2/6 kunjungan (`T4`, `T5`) |
| *Patient_15* | 2 | 1 | 2,40-5,75 | Seluruh kunjungan (2/2) |
| *Patient_16* | 5 | 4 | 14,41-23,38 | 1/5 kunjungan (`T4`) |
| *Patient_17* | 2 | 1 | 4,83-5,05 | Seluruh kunjungan (2/2) |
| *Patient_18* | 2 | 1 | 5,86-15,26 | Seluruh kunjungan (2/2) |
| *Patient_22* | 2 | 1 | 0,13-0,16 | Tidak ada |
| *Patient_23* | 4 | 3 | 0,72-18,23 | Tidak ada |
| *Patient_25* | 4 | 3 | 0,77-2,69 | Tidak ada |
| Total | 27 | 19 | 0,13-27,12 | 9/27 citra |

Tabel 4.2 Karakteristik subset uji

Berdasarkan luas acuan, subset uji terbagi atas 6 citra luka kecil (`< 2%` citra), 18 citra luka sedang (`2-20%`), dan 3 citra luka besar (`> 20%`). Empat pasangan memiliki $A_0$ acuan di bawah 1%, yaitu satu pasangan *Patient_22* (`P22T_2`) dan tiga pasangan *Patient_25* (`P25T_2`, `P25T_3`, `P25T_4`). Keragaman ukuran dan keberadaan penggaris tersebut dipertahankan untuk mencerminkan variasi kondisi pengambilan foto pada *dataset* LUTSeg [8]. Sebagai pembanding subset, subset latih (`94` citra dari 25 pasien) memiliki rentang luas acuan `0,21-41,51%` dengan 6 citra `< 2%` dan 18 citra berpenggaris, sedangkan subset validasi (`20` citra dari 6 pasien) memiliki rentang `0,73-36,99%` dengan 1 citra `< 2%` (*P7T_1*, `0,73%`) dan 3 citra berpenggaris.

---

## 4.3 Tempat Uji Coba

Pelatihan dan evaluasi SK-1 dijalankan pada layanan komputasi awan Google Colab Pro. Evaluasi SK-2, pengujian *backend*, dan pengujian aplikasi dijalankan secara luring pada komputer pribadi penulis di [isi: lokasi].

---

## 4.4 Waktu Uji Coba

Pelatihan SK-1 dilakukan pada [isi: tanggal mulai]-24 November 2026 dengan total waktu komputasi 15 *run* sebesar `10.890,9` detik atau sekitar 181,5 menit (3,03 jam) pada GPU NVIDIA L4. Evaluasi SK-2 dijalankan pada 24 November 2026. Pengujian SK-3 sampai SK-5 dijalankan pada [isi: tanggal pengujian SK-3 sampai SK-5].

---

## 4.5 Spesifikasi Peralatan Uji Coba

Spesifikasi perangkat keras dan perangkat lunak yang digunakan pada pelatihan maupun pengujian lokal tercantum pada Tabel 4.3.

| Peralatan | Spesifikasi |
|:----------|:------------|
| Pelatihan (Google Colab Pro) | GPU NVIDIA L4, PyTorch `2.14.1+cu130`, CUDA `13.0`, *driver* `580.82.07` |
| Pengujian lokal | Laptop GPU NVIDIA GeForce RTX 3050 Laptop 4 GB, Intel Core i7-12700H, RAM 16 GB (15,7 GB dapat digunakan), Windows 11 Pro 64-bit |
| Perangkat lunak aplikasi | Docker Compose, FastAPI, PostgreSQL, Vue 3 + Vite |
| Penggunaan memori GPU | Puncak `697,5 MB` (ResNet-34) dan `874,6 MB` (U-Net tanpa bobot awal) saat pelatihan |

Tabel 4.3 Spesifikasi peralatan uji coba

---

## 4.6 Hasil Eksperimen

### 4.6.1 Hasil SK-1: Perbandingan *Transfer Learning*

Tabel 4.4 menyajikan hasil lima konfigurasi pada 27 citra uji dalam rata-rata ± simpangan baku sampel ($\text{ddof} = 1$) antar tiga *seed* (`42, 123, 2024`). Rincian hasil per *run* tersedia pada Lampiran [isi].

| Konfigurasi | *Dice* Validasi | *Dice* Uji (Rata-rata) | *Dice* Uji (Median) | IoU | *Precision* | *Recall* | RAE (Median) |
|:------------|:---------------:|:----------------------:|:-------------------:|:---:|:-----------:|:--------:|:------------:|
| (1) U-Net tanpa bobot awal, [0, 1] | 0,669 ± 0,019 | 0,529 ± 0,006 | 0,625 ± 0,060 | 0,423 ± 0,003 | 0,539 ± 0,056 | 0,651 ± 0,023 | 0,357 ± 0,112 |
| (2) U-Net tanpa bobot awal, ImageNet | 0,660 ± 0,026 | 0,514 ± 0,064 | 0,639 ± 0,120 | 0,404 ± 0,062 | 0,523 ± 0,022 | 0,660 ± 0,059 | 0,484 ± 0,299 |
| **(3) ResNet34-UNet berbobot ImageNet, [0, 1]** | **0,782 ± 0,007** | **0,688 ± 0,038** | **0,763 ± 0,030** | **0,567 ± 0,039** | **0,637 ± 0,095** | **0,865 ± 0,074** | 0,258 ± 0,162 |
| (4) ResNet34-UNet berbobot ImageNet, ImageNet | 0,780 ± 0,004 | 0,687 ± 0,036 | 0,743 ± 0,052 | 0,562 ± 0,041 | 0,636 ± 0,076 | 0,850 ± 0,027 | **0,246 ± 0,072** |
| (5) ResNet34-UNet tanpa bobot awal, [0, 1] | 0,713 ± 0,026 | 0,558 ± 0,046 | 0,594 ± 0,026 | 0,430 ± 0,045 | 0,597 ± 0,013 | 0,686 ± 0,047 | 0,383 ± 0,134 |

Tabel 4.4 Hasil SK-1 pada 27 citra uji (rata-rata ± simpangan baku tiga *seed*)

Sebaran nilai *Dice* uji per *seed* dan rata-ratanya untuk kelima konfigurasi ditampilkan pada Gambar 4.1. Pada konfigurasi (3), nilai *Dice* uji masing-masing *seed* adalah `0,728` (*seed* 42), `0,652` (*seed* 123), dan `0,684` (*seed* 2024), sedangkan *Dice* validasinya berturut-turut `0,776`, `0,780`, dan `0,790`.

![Perbandingan Dice Uji SK-1 Per Seed](figures/gambar_4_1_dice_sk1.png)

Gambar 4.1 Sebaran nilai *Dice* uji per *seed* dan rata-rata ± SD tiga *seed* pada lima konfigurasi SK-1

Hasil uji *Wilcoxon signed-rank* berpasangan dua sisi pada selisih *Dice* per citra ($N = 27$) tercantum pada Tabel 4.5, dan pemecahan *Dice* uji berdasarkan kelompok luas acuan tercantum pada Tabel 4.6.

| Perbandingan | Selisih *Dice* (Rata-rata) | Citra Menang | $W$ | $p$ (Dua Sisi) |
|:-------------|:--------------------------:|:------------:|:---:|:--------------:|
| (3) vs (5): bobot ImageNet vs tanpa bobot awal | +0,130 | 24/27 | 20,0 | 0,000006 |
| (3) vs (1): ResNet34-UNet vs U-Net tanpa bobot awal | +0,159 | 23/27 | 27,0 | 0,000019 |
| (3) vs (4): normalisasi [0, 1] vs ImageNet | +0,001 | 18/27 | 122,0 | 0,111 |
| (5) vs (1): ResNet-34 vs U-Net, keduanya tanpa bobot awal | +0,030 | 12/27 | 184,0 | 0,915 |

Tabel 4.5 Uji *Wilcoxon signed-rank* berpasangan dua sisi pada selisih *Dice* ($N = 27$ citra)

| Konfigurasi | `< 2%` ($n = 6$) | `2-20%` ($n = 18$) | `> 20%` ($n = 3$) |
|:------------|:----------------:|:------------------:|:-----------------:|
| (1) U-Net, [0, 1] | 0,105 ± 0,038 | 0,619 ± 0,008 | 0,834 ± 0,016 |
| (2) U-Net, ImageNet | 0,085 ± 0,082 | 0,611 ± 0,066 | 0,792 ± 0,058 |
| (3) ResNet34-UNet, [0, 1] | 0,508 ± 0,107 | 0,716 ± 0,024 | 0,881 ± 0,021 |
| (4) ResNet34-UNet, ImageNet | 0,496 ± 0,073 | 0,723 ± 0,035 | 0,857 ± 0,008 |
| (5) ResNet-34 tanpa bobot awal, [0, 1] | 0,268 ± 0,065 | 0,608 ± 0,044 | 0,844 ± 0,022 |

Tabel 4.6 *Dice* rata-rata ± SD tiga *seed* menurut kelompok luas acuan

Pada catatan pelatihan, konfigurasi (5) mencapai *epoch* terbaik pada *epoch* `35`, `32`, dan `37` dari batas `40`, konfigurasi (1) pada *epoch* `39`, `40`, dan `27` dari `40`, sedangkan konfigurasi (2) pada *epoch* `7/22`, `34/40`, dan `40/40`. Konfigurasi (3) mencapai *epoch* terbaik pada *epoch* `25/40` (*seed* 42), `14/29` (*seed* 123, *Recall* `0,934` dan *Precision* `0,551`), dan `18/33` (*seed* 2024).

### 4.6.2 Hasil SK-2a: Kesalahan Pengukuran Luas Luka

Evaluasi SK-2a membandingkan luas relatif masker AI dengan masker acuan pada 27 citra uji untuk *seed* 2024 dan agregat tiga *seed* konfigurasi (3). Rangkuman metrik per kelompok luas disajikan pada Tabel 4.7 dan Tabel 4.8.

| Kelompok Luas Acuan | $n$ | Median RAE | Mean RAE | Bias Bertanda (SRE) | Bias (pp) | MAE (pp) | Pearson $r$ |
|:--------------------|----:|-----------:|---------:|--------------------:|----------:|---------:|------------:|
| Semua | 27 | 0,2234 | 1,4006 | +1,3589 | +1,88 | 2,31 | 0,9632 |
| `< 2%` | 6 | 2,1790 | 4,7902 | +4,7276 | +1,21 | 1,28 | -0,0289 |
| `2-20%` | 18 | 0,2228 | 0,4912 | +0,4495 | +2,12 | 2,72 | 0,8986 |
| `> 20%` | 3 | 0,0285 | 0,0774 | +0,0774 | +1,84 | 1,84 | 0,7157 |

Tabel 4.7 Kesalahan pengukuran luas luka SK-2a pada *seed* 2024 (27 citra uji)

| Kelompok Luas Acuan | $n$ | Median RAE | Mean RAE | Bias Bertanda (SRE) | Bias (pp) | MAE (pp) | Pearson $r$ |
|:--------------------|----:|-----------:|---------:|--------------------:|----------:|---------:|------------:|
| Semua | 27 | 0,2583 ± 0,1615 | 1,4981 ± 0,6492 | +1,4262 ± 0,7331 | +1,73 ± 2,11 | 2,56 ± 1,10 | 0,9563 ± 0,0078 |
| `< 2%` | 6 | 1,6661 ± 0,9946 | 5,1617 ± 1,9465 | +5,0965 ± 2,0119 | +1,32 ± 0,61 | 1,38 ± 0,55 | 0,0299 ± 0,0516 |
| `2-20%` | 18 | 0,2326 ± 0,1265 | 0,5047 ± 0,3175 | +0,4305 ± 0,4080 | +1,93 ± 2,33 | 2,85 ± 1,24 | 0,8786 ± 0,0240 |
| `> 20%` | 3 | 0,0944 ± 0,0591 | 0,1316 ± 0,0686 | +0,0592 ± 0,1594 | +1,40 ± 3,82 | 3,15 ± 1,63 | 0,8011 ± 0,1715 |

Tabel 4.8 Kesalahan pengukuran luas luka SK-2a rata-rata ± SD tiga *seed* (27 citra uji)

Empat contoh visualisasi kontur acuan dan prediksi *seed* 2024 ditampilkan pada Gambar 4.2 sampai Gambar 4.5. Pada `P10T_2` (*Dice* `0,9337`), kontur prediksi mengikuti batas luka besar (`27,12%` acuan vs `27,89%` prediksi). Pada `P17T_1` (*Dice* `0,6390`), kontur prediksi melebar melampaui batas acuan dari `5,05%` menjadi `10,47%`. Pada citra luka mikro `P22T_1` (*Dice* `0,1491`, luas acuan `0,13%`), kontur prediksi melingkupi area `1,59%` dengan deteksi positif palsu di area jari kaki dan latar belakang. Pada `P23T_1` (*Dice* `0,2012`), kontur acuan (`18,23%`) dan kontur prediksi (`22,77%`) terpisah sebagian area luka di sisi kiri bawah dan atas.

![Overlay Segmentasi P10T_2](figures/overlay_P10T_2.png)

Gambar 4.2 Contoh perbandingan kontur acuan (hijau) dan prediksi AI (merah) pada `P10T_2` (*Dice* `0,9337`)

![Overlay Segmentasi P17T_1](figures/overlay_P17T_1.png)

Gambar 4.3 Contoh perbandingan kontur acuan (hijau) dan prediksi AI (merah) pada `P17T_1` (*Dice* `0,6390`)

![Overlay Segmentasi P22T_1](figures/overlay_P22T_1.png)

Gambar 4.4 Contoh perbandingan kontur acuan (hijau) dan prediksi AI (merah) pada `P22T_1` (*Dice* `0,1491`)

![Overlay Segmentasi P23T_1](figures/overlay_P23T_1.png)

Gambar 4.5 Contoh perbandingan kontur acuan (hijau) dan prediksi AI (merah) pada `P23T_1` (*Dice* `0,2012`)

### 4.6.3 Hasil SK-2b: Kesalahan Perhitungan PAC

Evaluasi SK-2b dilakukan terhadap 19 pasangan kunjungan ($T_2$ sampai $T_n$ terhadap $T_1$). Ringkasan galat PAC dan kecocokan status tren tiga kelas tercantum pada Tabel 4.9, sedangkan matriks konfusi agregat tiga *seed* (57 evaluasi pasangan) tercantum pada Tabel 4.10.

| Kelompok Pasangan | Median \|ΔPAC\| (*seed* 2024) | Mean \|ΔPAC\| (*seed* 2024) | Cocok Tren (*seed* 2024) | Median \|ΔPAC\| (3-*seed*) | Mean \|ΔPAC\| (3-*seed*) | Cocok Tren (3-*seed*) |
|:------------------|------------------------------:|----------------------------:|-------------------------:|---------------------------:|-------------------------:|----------------------:|
| Semua ($n = 19$) | 10,52 pp | 47,57 pp | 16/19 (84,2%) | 16,33 ± 6,05 pp | 89,52 ± 51,87 pp | 15,00 ± 1,00/19 (78,9 ± 5,3%) |
| $A_0$ acuan $\ge 1\%$ ($n = 15$) | 10,25 pp | 12,45 pp | 13/15 (86,7%) | 10,84 ± 1,26 pp | 22,01 ± 14,86 pp | 11,33 ± 1,53/15 (75,6 ± 10,2%) |
| $A_0$ acuan `< 1%` ($n = 4$) | 156,52 pp | 179,27 pp | 3/4 (75,0%) | 222,54 ± 58,72 pp | 342,69 ± 191,89 pp | 3,67 ± 0,58/4 (91,7 ± 14,4%) |

Tabel 4.9 Rangkuman galat PAC dan kecocokan status tren pada 19 pasangan kunjungan SK-2b

Per *seed*, kecocokan tiga kelas pada seluruh 19 pasangan adalah `15/19` (`78,9%`, median `22,60 pp`) pada *seed* 42, `14/19` (`73,7%`, median `15,88 pp`) pada *seed* 123, dan `16/19` (`84,2%`, median `10,52 pp`) pada *seed* 2024. Distribusi kelas acuan pada 19 pasangan terdiri atas 10 pasangan `menurun` (`52,6%`), 7 pasangan `meningkat` (`36,8%`), dan 2 pasangan `stabil` (`10,5%`).

| Acuan \ Prediksi | `menurun` | `stabil` | `meningkat` | *Recall* Kelas |
|:-----------------|----------:|---------:|------------:|---------------:|
| `menurun` ($n = 30$) | 25 | 3 | 2 | 83,3% |
| `stabil` ($n = 6$) | 3 | 0 | 3 | 0,0% |
| `meningkat` ($n = 21$) | 1 | 0 | 20 | 95,2% |

Tabel 4.10 Matriks konfusi status tren agregat tiga *seed* pada SK-2b (57 evaluasi pasangan)

Pada *seed* 2024 ($n = 19$), kelas `menurun` benar `10/10` (`100,0%`), `meningkat` benar `6/7` (`85,7%`), dan `stabil` benar `0/2` (`0,0%`, terprediksi 1 `menurun` dan 1 `meningkat`). Dua pasangan yang selalu salah pada ketiga *seed* adalah `P10T_4` (`stabil` terprediksi `meningkat` di seluruh *seed*; $A_0$ acuan `14,30%` vs $A_0$ prediksi `6,89%`, `14,72%`, dan `12,38%`) serta `P17T_2` (`stabil` terprediksi `menurun` di seluruh *seed*; $A_0$ acuan `5,05%` vs $A_0$ prediksi `7,61%`, `12,06%`, dan `10,47%`). Satu kesalahan tambahan pada *seed* 2024 terjadi pada `P25T_4` ($A_0$ acuan `0,77%`, `meningkat` dengan $\text{PAC}_{\text{GT}} = -48,51\%$ menjadi `menurun` dengan $\text{PAC}_{\text{AI}} = +22,32\%$).

### 4.6.4 Hasil SK-2c: Sensitivitas Skala Foto

Pada pengujian skala $k \in \{0,7 \dots 1,3\}$, citra dengan masker acuan terpotong tepi bingkai pada $k > 1$ dikeluarkan dari statistik utama, yaitu `4` citra pada $k = 1,1$ (`P17T_2`, `P18T_1`, `P18T_2`, `P25T_4`), `7` citra pada $k = 1,2$, dan `8` citra pada $k = 1,3$. Tabel 4.11 merangkum metrik segmentasi pada semua citra valid per $k$ sekaligus pada subset tetap 19 citra yang tidak terpotong di seluruh nilai $k$.

| $k$ | $n_{\text{valid}}$ (Keluar) | *Dice* *s2024* | Med RAE *s2024* | *Dice* (3-*seed*) | Med RAE (3-*seed*) | *Dice* Subset Tetap ($n=19$, *s2024* / 3-*seed*) | Med RAE Subset Tetap ($n=19$, *s2024* / 3-*seed*) |
|----:|:---------------------------:|---------------:|----------------:|------------------:|-------------------:|:-----------------------------------------------:|:--------------------------------------------------:|
| 0,7 | 27 (0) | 0,6004 | 0,7627 | 0,5997 ± 0,0209 | 0,6488 ± 0,2277 | 0,6182 / 0,6225 ± 0,0297 | 0,8305 / 0,6460 ± 0,2910 |
| 0,8 | 27 (0) | 0,6257 | 0,4403 | 0,6341 ± 0,0415 | 0,4558 ± 0,2585 | 0,6282 / 0,6476 ± 0,0545 | 0,7341 / 0,5631 ± 0,2854 |
| 0,9 | 27 (0) | 0,6503 | 0,3147 | 0,6559 ± 0,0385 | 0,3596 ± 0,2329 | 0,6514 / 0,6639 ± 0,0488 | 0,7074 / 0,6036 ± 0,1964 |
| 1,0 | 27 (0) | 0,6842 | 0,2240 | 0,6882 ± 0,0380 | 0,2582 ± 0,1617 | 0,6755 / 0,6900 ± 0,0500 | 0,5533 / 0,4674 ± 0,2301 |
| 1,1 | 23 (4) | 0,7028 | 0,2598 | 0,7028 ± 0,0376 | 0,2298 ± 0,0951 | 0,7017 / 0,7029 ± 0,0454 | 0,5090 / 0,4160 ± 0,2404 |
| 1,2 | 20 (7) | 0,7187 | 0,2907 | 0,7200 ± 0,0307 | 0,3067 ± 0,1343 | 0,7094 / 0,7106 ± 0,0333 | 0,3218 / 0,3384 ± 0,1637 |
| 1,3 | 19 (8) | 0,7334 | 0,2548 | 0,7185 ± 0,0326 | 0,2621 ± 0,0990 | 0,7334 / 0,7185 ± 0,0326 | 0,2548 / 0,2621 ± 0,0990 |

Tabel 4.11 Hasil segmentasi SK-2c per faktor skala $k$ (citra valid dan subset tetap $n = 19$)

Pemeriksaan piksel prediksi pada area *padding* refleksi untuk $k < 1$ dirangkum pada Tabel 4.12. Pada $k = 0,7$, sebanyak 13 dari 27 citra (*seed* 2024) memiliki prediksi di luar bingkai asli dengan proporsi gabungan `10,76%` (`13.591 / 126.298` piksel). Membuang area *padding* menaikkan *Dice* rata-rata *seed* 2024 menjadi `0,6296` (+0,0293) dan menurunkan median RAE dari `0,7627` menjadi `0,5743`.

| $k$ | Citra dgn FP *Pad* (*s2024* / 3-*seed*) | Proporsi *Pad* thd Total Prediksi (*s2024* / 3-*seed*) | *Dice* Sebelum → Sesudah Buang *Pad* (*s2024* / 3-*seed*) | Med RAE Sebelum → Sesudah (*s2024* / 3-*seed*) |
|----:|:----------------------------------------:|:------------------------------------------------------:|:---------------------------------------------------------:|:------------------------------------------------|
| 0,7 | 13/27 / 14,33 ± 1,53 | 10,76% / 9,68 ± 0,99% | 0,6004 → 0,6296 / 0,5997 → 0,6223 | 0,7627 → 0,5743 / 0,6488 → 0,5223 |
| 0,8 | 12/27 / 11,33 ± 3,06 | 3,12% / 3,06 ± 0,83% | 0,6257 → 0,6382 / 0,6341 → 0,6448 | 0,4403 → 0,4403 / 0,4558 → 0,4652 |
| 0,9 | 11/27 / 10,00 ± 2,65 | 1,28% / 1,07 ± 0,46% | 0,6503 → 0,6572 / 0,6559 → 0,6616 | 0,3147 → 0,3133 / 0,3596 → 0,3407 |

Tabel 4.12 Proporsi prediksi pada area *padding* dan perbandingan metrik sebelum serta sesudah pembuangan *padding* pada $k < 1$

Efek penyekalaan kunjungan lanjutan terhadap PAC ($T_1$ tetap pada $k = 1$) tercantum pada Tabel 4.13. Pada perubahan skala kecil ($k = 0,9$ dan $1,1$), audit pasangan yang berubah status tren menunjukkan: pada *seed* 2024 terdapat `2/2` pasangan pada $k = 0,9$ (`P10T_4` berjarak `3,45 pp` dari ambang `±5%` dan `P25T_4` dengan $A_0 = 0,77\% < 1\%`) serta `2/4` pasangan pada $k = 1,1$ (`P16T_2` berjarak `2,90 pp` dan `P16T_5` berjarak `3,47 pp` dari batas `±5%`) yang memenuhi syarat dekat ambang atau $A_0 < 1\%$. Pada gabungan tiga *seed*, jumlahnya adalah `5/7` pasangan pada $k = 0,9$ dan `5/10` pasangan pada $k = 1,1$.

| $k$ | $n_{\text{pair}}$ (Keluar) | Med \|ΔPAC vs GT(1)\| (*s2024*) | Med \|ΔPAC vs semu_AI\| (*s2024*) | Med \|ΔPAC vs semu_GT\| (*s2024*) | Berubah Tren (*s2024*) | Med \|ΔPAC vs GT(1)\| (3-*seed*) | Berubah Tren (3-*seed*) |
|----:|:---------------------------:|--------------------------------:|----------------------------------:|----------------------------------:|-----------------------:|---------------------------------:|------------------------:|
| 0,7 | 19 (0) | 38,66 pp | 9,04 pp | 10,43 pp | 3/19 | 30,82 ± 8,91 pp | 3,67 ± 1,15/19 |
| 0,8 | 19 (0) | 25,09 pp | 7,63 pp | 11,60 pp | 3/19 | 23,71 ± 2,15 pp | 3,00 ± 1,00/19 |
| 0,9 | 19 (0) | 11,24 pp | 2,52 pp | 12,93 pp | 2/19 | 14,90 ± 7,92 pp | 2,33 ± 1,53/19 |
| 1,0 | 19 (0) | 10,51 pp | 0,00 pp | 10,51 pp | 0/19 | 16,30 ± 6,03 pp | 0,00 ± 0,00/19 |
| 1,1 | 16 (3) | 17,31 pp | 3,05 pp | 11,48 pp | 4/16 | 22,01 ± 4,30 pp | 3,33 ± 0,58/16 |
| 1,2 | 15 (4) | 35,10 pp | 6,68 pp | 16,83 pp | 3/15 | 39,38 ± 3,79 pp | 2,67 ± 0,58/15 |
| 1,3 | 14 (5) | 40,18 pp | 9,59 pp | 21,42 pp | 4/14 | 52,53 ± 11,97 pp | 3,00 ± 1,00/14 |

Tabel 4.13 Dampak penyekalaan foto kunjungan lanjutan terhadap PAC dan perubahan status tren (SK-2c)

### 4.6.5 Hasil SK-2d: Validasi Kalibrasi Penggaris Dua Titik

Hasil pembacaan skala penggaris pada enam citra dari tiga pasien berpenggaris penuh (*Patient_15*, *17*, dan *18*) tercantum pada Tabel 4.14. Pada *Patient_15*, resolusi citra $T_2$ (`480×640`) lebih kecil `0,75×` daripada $T_1$ (`640×853`), sehingga rasio `px/cm` mentah (`0,7448`) berada di bawah rentang `0,87-1,15`, lalu kembali ke `0,9929` setelah penyesuaian faktor resolusi. Pada *Patient_17*, rasio `px/cm` $T_2/T_1$ bernilai `1,8394` mentah dan `1,7903` setelah penyesuaian resolusi, sehingga ditandai di luar rentang `0,87-1,15`.

| Citra | Resolusi (px) | Jarak Penggaris (cm) | Δpx | px/cm | Rasio `T2/T1` Mentah | Rasio `T2/T1` Disesuaikan ($\sqrt{W \cdot H}$) | Luas GT (% / cm²) | Luas AI (% / cm²) |
|:------|:-------------:|---------------------:|------:|------:|:--------------------:|:----------------------------------------------:|-------------------:|-------------------:|
| `P15T_1` | 640×853 | 3 | 143,20 | 47,73 | - | - | 5,75% / 13,78 | 9,31% / 22,30 |
| `P15T_2` | 480×640 | 3 | 106,65 | 35,55 | 0,7448 | 0,9929 | 2,40% / 5,85 | 3,74% / 9,08 |
| `P17T_1` | 640×808 | 4 | 152,24 | 38,06 | - | - | 5,05% / 18,04 | 10,47% / 37,37 |
| `P17T_2` | 640×853 | 2 | 140,02 | 70,01 | 1,8394 | 1,7903 (ditandai) | 4,83% / 5,38 | 6,31% / 7,03 |
| `P18T_1` | 640×853 | 1 | 55,45 | 55,45 | - | - | 15,26% / 27,08 | 11,84% / 21,02 |
| `P18T_2` | 640×853 | 1 | 57,88 | 57,88 | 1,0437 | 1,0437 | 5,86% / 9,54 | 7,00% / 11,41 |

Tabel 4.14 Skala penggaris, rasio skala antarkunjungan, dan luas acuan vs AI (*seed* 2024) pada SK-2d

Perbandingan PAC relatif dan PAC $\text{cm}^2$ pada tiga pasangan kunjungan disajikan pada Tabel 4.15. Pada *Patient_17*, mode relatif acuan mencatat PAC `+4,35%` (`stabil`) sedangkan mode terkalibrasi acuan mencatat `+70,18%` (`menurun`); prediksi AI masing-masing `+39,74%` (`menurun`) dan `+81,19%` (`menurun`). Pada *Patient_15* dan *Patient_18*, kedua mode sama-sama menghasilkan status tren `menurun`.

| Pasien | $\text{PAC}_{\text{rel}}$ GT | $\text{PAC}_{\text{rel}}$ AI | ΔPAC Rel | Tren Rel (GT / AI / Cocok) | $\text{PAC}_{\text{cm}^2}$ GT | $\text{PAC}_{\text{cm}^2}$ AI | ΔPAC $\text{cm}^2$ | Tren $\text{cm}^2$ (GT / AI / Cocok) |
|:-------|-----------------------------:|-----------------------------:|---------:|:--------------------------:|--------------------------------:|--------------------------------:|-------------------:|:------------------------------------:|
| *Patient_15* | +58,19% | +59,86% | +1,67 pp | `menurun` / `menurun` / Ya | +57,55% | +59,28% | +1,73 pp | `menurun` / `menurun` / Ya |
| *Patient_17* | +4,35% | +39,74% | +35,39 pp | `stabil` / `menurun` / Tidak | +70,18% | +81,19% | +11,01 pp | `menurun` / `menurun` / Ya |
| *Patient_18* | +61,62% | +40,86% | -20,76 pp | `menurun` / `menurun` / Ya | +64,77% | +45,72% | -19,05 pp | `menurun` / `menurun` / Ya |

Tabel 4.15 Perbandingan PAC dan status tren antara mode relatif dan mode terkalibrasi pada SK-2d ($n = 3$ pasangan)

Simulasi perubahan jarak pada kunjungan kedua ($T_2$) tercantum pada Tabel 4.16. Pemetaan titik penggaris memenuhi $\Delta\text{px}_{\text{baru}} / \Delta\text{px}_{\text{lama}} = k$ pada seluruh 12 pengujian (galat $< 10^{-6}$). Pada $k = 0,8$ dan $k = 0,9$, seluruh tiga pasien valid; median $|\Delta\text{PAC}|$ terhadap $k = 1$ bernilai `9,72 pp` (relatif) vs `11,04 pp` ($\text{cm}^2$) pada $k = 0,8$, serta `2,69 pp` (relatif) vs `5,25 pp` ($\text{cm}^2$) pada $k = 0,9$. Contohnya pada `P15T_2` di $k = 0,8$, luas prediksi `%` turun dari `3,74%` menjadi `3,29%` (bukan $0,64 \times 3,74\% = 2,39\%$). Pada $k = 1,1$ dan $k = 1,2$, seluruh tiga pasien dikeluarkan karena batas luka acuan atau koordinat titik penggaris keluar bingkai foto (`0/3` valid).

| $k$ | Pasien | Status Pengeluaran (Alasan) | $\text{PAC}_{\text{rel}}$ AI ($\Delta$ vs $k=1$) | $\text{PAC}_{\text{cm}^2}$ AI ($\Delta$ vs $k=1$) |
|----:|:-------|:----------------------------|-------------------------------------------------:|---------------------------------------------------:|
| 0,8 | *Patient_15* | Valid | +64,70% (+4,84 pp) | +44,04% (-15,24 pp) |
| 0,8 | *Patient_17* | Valid | +49,46% (+9,72 pp) | +75,35% (-5,84 pp) |
| 0,8 | *Patient_18* | Valid | +54,47% (+13,61 pp) | +34,68% (-11,04 pp) |
| 0,9 | *Patient_15* | Valid | +62,55% (+2,69 pp) | +53,09% (-6,19 pp) |
| 0,9 | *Patient_17* | Valid | +37,54% (-2,20 pp) | +75,94% (-5,25 pp) |
| 0,9 | *Patient_18* | Valid | +50,38% (+9,52 pp) | +43,77% (-1,95 pp) |
| 1,1 | *Patient_15* | Keluar (`ruler_out_of_bounds`, $x_2' = 487,37 > 480$) | +52,57% (-7,29 pp) | N/A (ditolak *backend*) |
| 1,1 | *Patient_17* | Keluar (`gt_clipped`) | +32,29% (-7,45 pp) | +82,55% (+1,36 pp) |
| 1,1 | *Patient_18* | Keluar (`gt_clipped; ruler_out_of_bounds`, $x_2' = 646,22$) | +38,12% (-2,74 pp) | N/A (ditolak *backend*) |
| 1,2 | *Patient_15* | Keluar (`ruler_out_of_bounds`, $x_2' = 507,14 > 480$) | +48,88% (-10,98 pp) | N/A (ditolak *backend*) |
| 1,2 | *Patient_17* | Keluar (`gt_clipped; ruler_out_of_bounds`, $x_2' = 649,50$) | +27,06% (-12,68 pp) | N/A (ditolak *backend*) |
| 1,2 | *Patient_18* | Keluar (`gt_clipped; ruler_out_of_bounds`, $x_2' = 668,92$) | +25,24% (-15,62 pp) | N/A (ditolak *backend*) |

Tabel 4.16 Simulasi perubahan jarak hanya pada $T_2$ terhadap PAC mode relatif dan terkalibrasi

Sensitivitas terhadap galat klik (1.000 pengulangan Gaussian per $\sigma$ dan pasien dengan masker AI tetap) dirangkum pada Tabel 4.17. Tidak ada satu pun pengulangan yang ditolak oleh `compute_and_validate_calibration` (`0/1000`), dan tidak ada perubahan status tren pada ketiga pasien (`0/1000`).

| $\sigma$ (px) | Pasien | Luas $T_1$ $\text{cm}^2$ Median (2,5-97,5%) | Luas $T_2$ $\text{cm}^2$ Median (2,5-97,5%) | $\text{PAC}_{\text{cm}^2}$ Median (2,5-97,5%) | Ditolak / Tren Berubah |
|--------------:|:-------|--------------------------------------------:|--------------------------------------------:|-----------------------------------------------:|:----------------------:|
| 1,0 | *Patient_15* | 22,29 (21,47-23,18) | 9,06 (8,65-9,55) | +59,33% (+56,78 hingga +61,75%) | 0 / 0 |
| 1,0 | *Patient_17* | 37,35 (36,03-38,62) | 7,03 (6,76-7,29) | +81,17% (+80,12 hingga +82,20%) | 0 / 0 |
| 1,0 | *Patient_18* | 20,98 (19,12-23,17) | 11,42 (10,50-12,55) | +45,45% (+37,99 hingga +52,44%) | 0 / 0 |
| 2,0 | *Patient_15* | 22,30 (20,76-24,14) | 9,09 (8,20-10,15) | +59,25% (+53,64 hingga +64,14%) | 0 / 0 |
| 2,0 | *Patient_17* | 37,29 (34,67-40,16) | 7,00 (6,47-7,65) | +81,25% (+79,01 hingga +83,23%) | 0 / 0 |
| 2,0 | *Patient_18* | 21,06 (17,37-25,89) | 11,29 (9,43-14,03) | +46,47% (+28,59 hingga +59,40%) | 0 / 0 |

Tabel 4.17 Sensitivitas luas $\text{cm}^2$ dan PAC $\text{cm}^2$ terhadap perturbasi koordinat penggaris

### 4.6.6 Hasil SK-3: Logika Sistem dan Narasi

[menunggu eksperimen]

### 4.6.7 Hasil SK-4: Fungsi dan Kecepatan Aplikasi Web

[menunggu eksperimen]

### 4.6.8 Hasil SK-5: Keterbacaan Narasi

[menunggu eksperimen]

---

## 4.7 Analisis Hasil Eksperimen

### 4.7.1 Analisis SK-1

Keunggulan kinerja segmentasi pada SK-1 bersumber dari bobot awal ImageNet, bukan dari penambahan kapasitas arsitektur. Konfigurasi (3) meraih *Dice* uji rata-rata `0,688`, lebih tinggi `+0,130` daripada ResNet-34 tanpa bobot awal `(5)` dan `+0,159` daripada U-Net tanpa bobot awal `(1)` dengan `p < 0,0001` pada keduanya (Tabel 4.5). Sementara itu, selisih antara kedua arsitektur tanpa bobot awal `(5)` vs `(1)` bernilai `+0,030` dan tidak signifikan secara statistik (`p = 0,915`). Keempat kesimpulan uji *Wilcoxon* tidak berubah jika memakai batas koreksi Bonferroni `0,0125`. Hasil tersebut sejalan dengan pertimbangan pada Subbab 3.6 bahwa jumlah data latih sebanyak `94` citra memerlukan *transfer learning*.

Skema normalisasi masukan `[0, 1]` maupun statistik ImageNet tidak memberikan perbedaan bermakna pada bobot *pretrained* (selisih `+0,001`; `p = 0,111`). Pemilihan normalisasi `[0, 1]` untuk sistem didasarkan pada kesamaan prapemrosesan *backend*, bukan keunggulan akurasi. Hal ini dimungkinkan karena seluruh parameter jaringan ikut disesuaikan (*fine-tune*) selama pelatihan sehingga lapisan awal dan *batch normalization* beradaptasi dengan skala masukan, meskipun mekanisme ini tidak diuji secara terpisah.

Pada konfigurasi (3), nilai *Recall* (`0,865`) jauh lebih tinggi daripada *Precision* (`0,637`), yang mengindikasikan kecenderungan model memprediksi area luka lebih luas daripada acuan (*over-segmentation*). Bias luas tersebut diukur lebih lanjut pada SK-2a.

Ukuran luka sangat menentukan akurasi segmentasi. Pada kelompok `< 2%` (`n = 6`), rata-rata *Dice* konfigurasi terbaik hanya `0,508` dan turun menjadi `0,105` pada U-Net tanpa bobot awal (Tabel 4.6), sedangkan pada kelompok sedang (`2-20%`) dan besar (`> 20%`) nilai *Dice* mencapai `0,716` dan `0,881`. Selisih antara rata-rata (`0,688`) dan median (`0,763`) pada konfigurasi (3) menunjukkan bahwa nilai rata-rata tertarik turun oleh citra luka mikro dan kasus sulit seperti `P23T_1` (*Dice* rata-rata tiga *seed* `0,189`), sehingga kedua ukuran pemusatan perlu dilaporkan bersama.

Variasi antar-*seed* pada konfigurasi (3) cukup terasa dengan simpangan baku `0,038` dan rentang per *seed* `0,652` sampai `0,728`. *Seed* 123 yang berhenti lebih awal pada *epoch* `14` dari `29` menghasilkan *over-segmentation* lebih kuat (*Recall* `0,934`, *Precision* `0,551`). Karena nilai *Dice* validasi ketiga *seed* berdekatan (`0,776-0,790`), penunjukan *seed* 2024 sebagai model utama merupakan konsekuensi aturan seleksi pada data validasi (`0,790`), bukan bukti superioritas intrinsik atas *seed* lain; *seed* 42 yang memiliki *Dice* uji tertinggi (`0,728`) sengaja tidak dipilih untuk menghindari kebocoran seleksi terhadap data uji, dan rata-rata tiga *seed* tetap dijadikan angka utama.

Terdapat selisih antara *Dice* validasi (`0,782`) dan *Dice* uji (`0,688`) pada konfigurasi (3). Data `split_v2` mengonfirmasi bahwa subset validasi (`20` citra) hanya memuat satu citra `< 2%` (`P7T_1`, `0,73%` atau `5%` dari validasi), sedangkan subset uji (`27` citra) memuat enam citra `< 2%` (`22,2%` dari uji). Proporsi luka kecil yang lebih tinggi pada data uji berkontribusi menurunkan rata-rata *Dice* uji.

### 4.7.2 Analisis SK-2a

Nilai median RAE (`0,2234` pada *seed* 2024; `0,2583 ± 0,1615` pada tiga *seed*) dipakai sebagai ukuran utama karena rata-rata RAE (`1,4006` pada *seed* 2024; `1,4981 ± 0,6492` pada tiga *seed*) tertarik naik secara ekstrem oleh kelompok luka mikro `< 2%` (rata-rata RAE `4,79` sampai `5,16`).

Selaras dengan rasio *Recall* dan *Precision* pada SK-1, galat luas bertanda (SRE) bernilai positif pada seluruh kelompok ukuran maupun agregat (`+1,3589` atau `+1,88 pp` pada *seed* 2024; `+1,4262 ± 0,7331` atau `+1,73 ± 2,11 pp` pada tiga *seed*), mengonfirmasi bias *over-segmentation*.

Kelompok luka `< 2%` memiliki korelasi Pearson mendekati nol (`r = -0,0289` pada *seed* 2024; `0,0299 ± 0,0516` pada tiga *seed*) dengan median RAE `2,179` dan `1,666`, menandakan pengukuran luas pada luka mikro tidak andal. Pada kelompok `2-20%` (median RAE `0,2228` dan `0,2326`; `r = 0,899` dan `0,879`) serta `> 20%` (median RAE `0,0285` dan `0,0944`; `r = 0,716` dan `0,801`), galat relatif turun tajam. Sebagai catatan statistik, nilai korelasi Pearson pada keseluruhan 27 citra (`r = 0,9632` dan `0,9563`) dihitung dari citra berulang milik delapan pasien yang tidak sepenuhnya independen.

### 4.7.3 Analisis SK-2b

Sebagai capaian utama SK-2b, kecocokan status tren tiga kelas rata-rata tiga *seed* adalah `78,9 ± 5,3%` (`15,00 ± 1,00` dari 19 pasangan), dengan median $|\Delta\text{PAC}| = 16,33 \pm 6,05\text{ pp}$. Capaian ini berada di atas pembanding menebak kelas mayoritas `menurun` (`10/19 = 52,6%`), namun lebih rendah daripada angka tunggal *seed* 2024 (`16/19 = 84,2%`). Rata-rata $|\Delta\text{PAC}|$ (`89,52 pp`) tidak dipakai sebagai angka utama karena didorong oleh pasangan $A_0 < 1\%$.

Pada matriks konfusi tiga *seed* (Tabel 4.10), model lebih andal mengenali kelas `menurun` (*recall* `83,3%`, `25/30`) dan `meningkat` (*recall* `95,2%`, `20/21`), sedangkan kelas `stabil` tidak pernah terdeteksi benar (`0/6` pada tiga *seed*; `0/2` pada *seed* 2024). Kegagalan pada kelas `stabil` terjadi karena median galat PAC model (`10,5-16,3 pp`) lebih besar daripada lebar zona toleransi `±5,0%`, bukan alasan untuk mengubah ambang batas klinis tersebut.

Empat pasangan dengan $A_0$ acuan `< 1%` (`P22T_2`, `P25T_2`, `P25T_3`, `P25T_4`) menghasilkan median galat PAC sebesar `156,52 pp` (*seed* 2024) dan `222,54 ± 58,72 pp` (tiga *seed*) karena penyebut $A_0$ yang kecil memperkuat variasi piksel menjadi ratusan persen. Oleh karena itu, tingginya kecocokan arah tren pada kelompok ini (`3/4` pada *seed* 2024; `3,67/4` pada tiga *seed*) bukan bukti ketepatan perhitungan nilai PAC.

Pada kelompok utama $A_0 \ge 1\%$, dua pasangan yang selalu keliru pada ketiga *seed* adalah `P10T_4` (`stabil` menjadi `meningkat`) dan `P17T_2` (`stabil` menjadi `menurun`). Keduanya bersumber dari selisih prediksi pada kunjungan awal $A_0$ (*P10T_1* terukur `6,89-14,72%` vs acuan `14,30%`; *P17T_1* terukur `7,61-12,06%` vs acuan `5,05%`) yang menggeser seluruh perbandingan PAC berikutnya. Seluruh 19 pasangan juga berbagi *baseline* dari delapan pasien yang sama sehingga tidak saling independen.

### 4.7.4 Analisis SK-2c

Penyekalaan citra lanjutan mengonfirmasi Persamaan 3.13 dan 4.3: nilai $\text{PAC}_{\text{AI}}(k)$ bergeser mengikuti hubungan geometri $A \propto k^2$, ditunjukkan oleh kecilnya median selisih terhadap $\text{PAC}_{\text{semu\_AI}}$ (`2,52 pp` pada $k = 0,9$ dan `3,05 pp` pada $k = 1,1$ di *seed* 2024). Perubahan skala linear sebesar ±10% saja sudah menggeser status tren pada `2/19` pasangan ($k = 0,9$) dan `4/16` pasangan ($k = 1,1$) pada *seed* 2024. Sebagian besar perubahan tersebut (`2/2` dan `2/4` pada *seed* 2024; `5/7` dan `5/10` pada gabungan tiga *seed*) terjadi pada pasangan yang nilai $\text{PAC}_{\text{GT}}(1)$-nya berada dalam jarak `≤ 5 pp` dari ambang `±5%` atau ber-$A_0 < 1\%$.

Pada pemeriksaan segmentasi, nilai *Dice* meningkat monoton seiring perbesaran $k$, baik pada sampel tersisa (Tabel 4.11) maupun pada subset tetap 19 citra yang tidak terpotong di seluruh $k$ (`0,618` pada $k = 0,7$ naik menjadi `0,675` pada $k = 1,0$ dan `0,733` pada $k = 1,3$ untuk *seed* 2024). Dengan demikian, peningkatan *Dice* saat luka diperbesar bukan artefak bias seleksi pemotongan tepi, melainkan konsisten dengan bertambahnya piksel efektif objek pada resolusi masukan jaringan `256 × 256` piksel.

Sebaliknya, saat citra diperkecil ($k = 0,7$), sebanyak `10,76%` piksel prediksi *seed* 2024 jatuh pada area *padding* refleksi (`13/27` citra). Membuang area *padding* menaikkan *Dice* dari `0,6004` menjadi `0,6296`, tetapi masih berada di bawah *Dice* pada $k = 1,0$ (`0,6842`). Artinya, penurunan kinerja saat foto lebih jauh bersifat nyata sekaligus sebagian diperberat oleh artefak batas *padding* refleksi.

Simulasi SK-2c hanya memodelkan *crop* dan *padding* skala linear, belum memodelkan kekaburan gerak (*blur*), perubahan sudut perspektif tiga dimensi, ataupun variasi pencahayaan antarkunjungan.

### 4.7.5 Analisis SK-2d

Kasus *Patient_17* membuktikan fungsi koreksi jarak pada kalibrasi dua titik. Pemeriksaan figur zoom mengonfirmasi titik penggaris menempel tepat pada garis skala (4 cm di `P17T_1` dan 2 cm di `P17T_2`), dengan rasio skala $T_2/T_1$ sebesar `1,79` setelah koreksi resolusi (foto kunjungan kedua diambil lebih dekat). Tanpa kalibrasi, PAC relatif acuan hanya `+4,35%` (`stabil`) karena perbesaran gambar menutupi penyusutan luka, sedangkan setelah kalibrasi PAC $\text{cm}^2$ acuan tercatat `+70,18%` (`menurun`). Pada masker AI, PAC mode relatif (`+39,74%`) dan mode terkalibrasi (`+81,19%`) sama-sama berstatus `menurun`, sehingga ketidakcocokan `P17T_2` pada SK-2b sebagian disebabkan oleh batas mode relatif terhadap perubahan jarak nyata. Sebaliknya, *Patient_15* (rasio `0,99`) dan *Patient_18* (rasio `1,04`) diambil pada jarak serupa, sehingga hasil kedua mode sejalan. Temuan nyata ini baru berasal dari `n = 1` pasien berjarak beda (*Patient_17*) dan mensyaratkan penggaris diletakkan sebidang dengan luka.

Pada simulasi skala kunjungan kedua (Tabel 4.16), kalibrasi menghilangkan komponen distorsi geometri kamera ($\Delta\text{px}_{\text{baru}} = k \times \Delta\text{px}_{\text{lama}}$ dengan galat $< 10^{-6}$). Namun pada $k = 0,8$ dan $k = 0,9$, nilai $\text{PAC}_{\text{cm}^2}$ AI tetap bergeser dengan median `11,04 pp` dan `5,25 pp`, besarnya tidak lebih kecil daripada pergeseran PAC relatif (`9,72 pp` dan `2,69 pp`). Penyebabnya adalah luas prediksi segmentasi AI pada citra berskala kecil tidak menyusut tepat sebesar $k^2$ (contohnya `P15T_2` pada $k = 0,8$ hanya menyusut dari `3,74%` menjadi `3,29%`, alih-alih `2,39%`), sehingga ketika dikalikan faktor pembesar kalibrasi $1/k^2$, selisih segmentasi tersebut terlipatgandakan. Selain itu, pada $k \ge 1,1$, penggaris atau luka keluar bingkai pada seluruh `3/3` pasien, menunjukkan keterbatasan ruang bingkai jika penggaris terlalu dekat ke tepi foto.

Uji sensitivitas klik menunjukkan bahwa panjang segmen penggaris memengaruhi kestabilan PAC $\text{cm}^2$. Segmen pendek `1 cm` (`55-58` piksel pada *Patient_18*) menghasilkan selang PAC $\text{cm}^2$ (`2,5-97,5%`) selebar `14,45 pp` (`+37,99%` sampai `+52,44%`) pada $\sigma = 1$ px dan `30,81 pp` (`+28,59%` sampai `+59,40%`) pada $\sigma = 2$ px. Segmen yang lebih panjang pada *Patient_17* (`140-152` piksel) hanya berselang `2,08 pp` dan `4,22 pp` pada $\sigma$ yang sama. Status tren tidak berubah pada `1.000` simulasi karena PAC awal ketiga pasien jauh dari batas `±5%`, namun pasangan dengan PAC di sekitar ambang akan berisiko berpindah kelas. Aturan `compute_and_validate_calibration` saat ini baru menolak segmen di bawah `2%` diagonal foto (`~21` piksel pada `640×853`), sehingga peringatan khusus untuk segmen pendek relevan ditambahkan pada saran Bab 5. Karena hanya tersedia `n = 3` pasangan berpenggaris penuh, analisis SK-2d bersifat deskriptif tanpa uji signifikansi statistik.

### 4.7.6 Jawaban atas Empat Permasalahan Bab 1.2

1. **Subjektivitas dan inkonsistensi pengukuran manual luas ulkus kusta:** Model U-Net ber-*encoder* ResNet-34 normalisasi `[0, 1]` menghasilkan segmentasi otomatis dengan *Dice* rata-rata `0,688 ± 0,038` (median `0,763`) pada 27 citra uji, unggul signifikan atas U-Net tanpa bobot awal (`p = 0,000019`). Kinerja tergolong kuat pada luka berukuran `2-20%` (*Dice* `0,716`; median RAE `0,233`) dan `> 20%` (*Dice* `0,881`), namun model cenderung *over-segment* (bias luas positif) dan tidak andal pada luka mikro `< 2%` (*Dice* `0,508`; korelasi `r = 0,03`).
2. **Integrasi segmentasi, pelacakan longitudinal PAC, dan penyusunan narasi:** Alur segmentasi dan PAC pada 19 pasangan kunjungan uji mencapai kecocokan status tren tiga kelas sebesar `78,9 ± 5,3%` pada rata-rata tiga *seed* (`84,2%` pada *seed* 2024; di atas tebakan kelas mayoritas `52,6%`), andal membedakan penyusutan (`83,3%`) dan perluasan (`95,2%`), tetapi belum mampu menangkap kelas `stabil` (`0/6`). Pengujian integrasi modul narasi LLM serta kelayakan fungsi dan latensi antarmuka web (SK-3 dan SK-4) `[menunggu eksperimen]`.
3. **Pembatasan risiko halusinasi LLM melalui *factual grounding*:** Arsitektur *prompt* lima parameter terukur dan templat cadangan lokal telah dirancang pada Bab 3, namun pengujian otomatis kepatuhan angka dan privasi (SK-3) serta penilaian keterbacaan tenaga medis (SK-5) `[menunggu eksperimen]`.
4. **Pengukuran pengaruh perubahan jarak pemotretan dan efektivitas kalibrasi:** Variasi jarak linear sebesar ±10% menggeser PAC mengikuti geometri $k^2$ dan langsung mengubah status tren pada sebagian pasangan di sekitar ambang `±5%` atau $A_0 < 1\%$. Kalibrasi penggaris dua titik mampu mengoreksi perbedaan jarak kamera pada kasus nyata *Patient_17* (rasio skala `1,79`), tetapi pada simulasi perubahan jarak, luas prediksi model tetap bergantung pada skala citra masukan sehingga PAC $\text{cm}^2$ masih bergeser pada $k = 0,8$ dan $0,9$, dan kepresisiannya menurun jika segmen klik penggaris pendek (`1 cm`).

### 4.7.7 Keterbatasan Eksperimen

1. **Ketidakindependenan sampel uji dan pasangan:** Sebanyak 27 citra uji berasal dari 8 pasien dan 19 pasangan kunjungan berbagi *baseline* pasien yang sama, sehingga uji *Wilcoxon* dan korelasi Pearson berfungsi sebagai bukti pendukung, bukan bukti dari 27 atau 19 pengamatan bebas penuh.
2. **Konvergensi pelatihan pada konfigurasi tanpa bobot awal:** Beberapa *run* pada konfigurasi (1) dan (5) masih mencapai *epoch* terbaik mendekati batas 40 *epoch* (`epoch 32-40`), sehingga keduanya belum tentu konvergen penuh dan selisih keunggulan *transfer learning* bisa sedikit lebih kecil jika pelatihan diperpanjang.
3. **Perbedaan determinisme lintas perangkat:** Eksekusi *checkpoint* yang sama pada GPU berbeda menghasilkan selisih minor kernel CUDA, misalnya luas prediksi `P10T_1` (*seed* 2024) bernilai `8.112` piksel pada GPU NVIDIA L4 dan `8.124` piksel pada RTX 3050 (selisih `0,15%`; median RAE $k = 1,0$ sebesar `0,2234` vs `0,2240`), jauh lebih kecil daripada galat RAE model.
4. **Konteks pembanding lintas studi:** Monroy dkk. [14] melaporkan *F1-score* `80,3%` menggunakan U-Net pada *dataset* CO2Wounds dengan pemotongan kotak pembatas luka oleh YOLOv4. Angka tersebut tidak dapat dibandingkan secara langsung karena perbedaan *dataset*, jumlah sampel, dan tahap prapemrosesan pemotongan objek.
5. **Keterbatasan sampel kalibrasi dan cakupan simulasi:** Analisis SK-2d hanya bertumpu pada `n = 3` pasien berpenggaris penuh (`n = 1` kasus perubahan jarak nyata) dan simulasi SK-2c/SK-2d hanya menguji skala isotropik tanpa distorsi perspektif tiga dimensi, kekaburan (*blur*), ataupun perubahan pencahayaan. Selain itu, skenario SK-3, SK-4, dan SK-5 belum dieksekusi pada tahap ini (`[menunggu eksperimen]`).
