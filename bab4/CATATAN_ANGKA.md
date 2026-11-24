# Catatan Verifikasi Angka dan Sumber Bab 4 (`CATATAN_ANGKA.md`)

Seluruh angka pada [BAB4_DRAF.md](BAB4_DRAF.md) diverifikasi langsung terhadap berkas hasil eksperimen dan metadata di repositori branch `ml-sk2` (per `dd224a9`), tanpa menjalankan eksperimen baru atau mengedit kode pelatihan/*backend*.

---

## (a) Pemetaan Angka Utama ke Berkas Sumber

| Bagian di `BAB4_DRAF.md` | Angka / Tabel / Gambar | Berkas Sumber di Repositori |
|:-------------------------|:-----------------------|:----------------------------|
| 4.1 (SD, Wilcoxon 2-sisi, N=27) | `ddof=1`, `W`, `p` dua sisi, citra menang | `ml/experiments/sk1_per_image.csv`, `ml/experiments/sk1_summary.md` |
| 4.2 & Tabel 4.2 | `27` citra, `8` pasien, `19` pasangan, rentang GT `256×256`, jumlah penggaris (`9/27`), rincian latih (`94`)/val (`20`, `1` citra `<2%`) | `ml/data/splits/split_v2.json`, `ml/reports/dataset_inventory_per_image.csv`, `ml/experiments/sk2/sk2a_per_image.csv` |
| 4.4 & 4.5 (Tabel 4.3) | Total durasi 15 *run* (`10.890,9 dtk = 181,5 menit`), spec L4/PyTorch/CUDA/`driver`, puncak VRAM (`697,5 MB` & `874,6 MB`), CPU/RAM/OS lokal | `ml/experiments/*/result.json` (15 berkas), kueri sistem lokal (`RTX 3050 4 GB, i7-12700H, RAM 15,7/16 GB, Windows 11 Pro`) |
| 4.6.1 & Tabel 4.4 | *Dice* val/uji, *median Dice*, IoU, *Precision*, *Recall*, *median RAE*, *epoch* terbaik per *run* | `ml/experiments/sk1_summary.md`, `ml/experiments/*/result.json` |
| Gambar 4.1 | Sebaran *Dice* per *seed* dan rata-rata ± SD tiga *seed* | `ml/src/make_bab4_figures.py` → `bab4/figures/gambar_4_1_dice_sk1.png` |
| Tabel 4.5 & Tabel 4.6 | *Wilcoxon* berpasangan dua sisi & *Dice* per kelompok luas (`<2%`, `2-20%`, `>20%`) | `ml/experiments/sk1_per_image.csv` |
| 4.6.2 (Tabel 4.7–4.8) | Metrik SK-2a *seed* 2024 dan 3-*seed* (RAE, SRE, Bias pp, MAE pp, Pearson $r$) | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2a_per_image.csv` |
| Gambar 4.2–4.5 | 4 figur *overlay* (`P10T_2`, `P17T_1`, `P22T_1`, `P23T_1`) | `ml/experiments/sk2/figures/overlay_*.png` (disalin ke `bab4/figures/`) |
| 4.6.3 (Tabel 4.9–4.10) | Galat PAC, kecocokan 3 kelas, matriks konfusi (57 evaluasi), kasus salah `P10T_4`/`P17T_2`/`P25T_4`, pembanding mayoritas `10/19` (`52,6%`) | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2b_per_pair.csv` |
| 4.6.4 (Tabel 4.11–4.13) | Sensitivitas skala $k \in \{0,7 \dots 1,3\}$, subset tetap $n=19$, FP area *padding*, audit ambang $k=0,9/1,1$ | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2c_per_image.csv`, `ml/experiments/sk2/sk2c_per_pair.csv`, `ml/experiments/sk2/sk2c_check_c1_subset.csv`, `ml/experiments/sk2/sk2c_check_c2_padding.csv`, `ml/experiments/sk2/sk2c_check_c3_boundary.csv` |
| 4.6.5 (Tabel 4.14–4.17) | Skala penggaris, rasio `T2/T1`, perbandingan PAC relatif vs $\text{cm}^2$, simulasi $k \in \{0,8;0,9;1,1;1,2\}$, *jitter* $\sigma=1/2$ px (`1.000` *draw*) | `ml/experiments/sk2/sk2_summary.md`, `ml/experiments/sk2/sk2d_calibration_points.csv`, `ml/experiments/sk2/sk2d_per_image.csv`, `ml/experiments/sk2/sk2d_per_pair.csv`, `ml/experiments/sk2/sk2d_simulasi_jarak.csv`, `ml/experiments/sk2/sk2d_jitter.csv` |

---

## (b) Selisih Draf Dasar vs Berkas Repo & Fakta Verifikasi

1. **Durasi total 15 *run* SK-1 (Subbab 4.4):**
   - Draf dasar: `175,5 menit (2,93 jam)`.
   - Berkas repo (jumlah tepat `duration_sec` dari 15 `result.json`): **`10.890,9` detik = `181,5` menit (`3,03` jam)** (selisih `+6,0` menit). Dipakai angka repo.
2. **Jumlah citra luka kecil `< 2%` pada subset validasi (Subbab 4.2 & 4.7.1):**
   - Draf dasar meminta konfirmasi apakah validasi final (`20` citra) bebas luka `< 2%`.
   - Verifikasi `split_v2.json` dan masker `256×256` (`NEAREST > 127`): subset validasi memuat **`1` citra `< 2%`**, yaitu `P7T_1` (`0,7339%`, `5,0%` dari 20 citra validasi), sedangkan subset uji memuat **`6` citra `< 2%`** (`0,1282%` sampai `1,3107%`, `22,2%` dari 27 citra uji). Teks di 4.7.1 disesuaikan ke fakta ini.
3. **Jenis simpangan baku dan sisi uji *Wilcoxon* (Subbab 4.1 & Tabel 4.4–4.5):**
   - Simpangan baku antar-3-*seed*: terbukti **simpangan baku sampel ($\text{ddof} = 1$)** (`0,0379` pada konfigurasi (3), cocok persis dengan `sk1_summary.md` dan Tabel 4.4; bukan $\text{ddof} = 0$ `0,0309`).
   - Uji *Wilcoxon signed-rank* berpasangan pada selisih rata-rata *Dice* per citra ($N = 27$): terbukti memakai uji **dua sisi (`alternative="two-sided"`)**:
     - `(3) vs (5)`: $W = 20,0$, $p = 0,00000553$ (tercatat `0,000006` di draf dasar; satu sisi `0,000003`)
     - `(3) vs (1)`: $W = 27,0$, $p = 0,00001879$ (tercatat `0,000019` di draf dasar; satu sisi `0,000009`)
     - `(3) vs (4)`: $W = 122,0$, $p = 0,11105$ (tercatat `0,111` di draf dasar; satu sisi `0,056`)
     - `(5) vs (1)`: $W = 184,0$, $p = 0,91531$ (tercatat `0,915` di draf dasar; satu sisi `0,552`)
4. ***Epoch* terbaik tiap *run* dari `result.json` (`best_epoch / epochs_ran`):**
   - `(1) unet_scratch [0,1]`: `39/40` (*seed* 42), `40/40` (*seed* 123), `27/40` (*seed* 2024)
   - `(2) unet_scratch ImageNet`: `7/22` (*seed* 42), `34/40` (*seed* 123), `40/40` (*seed* 2024)
   - `(3) resnet34_pretrained [0,1]`: `25/40` (*seed* 42), `14/29` (*seed* 123), `18/33` (*seed* 2024)
   - `(4) resnet34_pretrained ImageNet`: `22/37` (*seed* 42), `20/35` (*seed* 123), `18/33` (*seed* 2024)
   - `(5) resnet34_random [0,1]`: `35/40` (*seed* 42), `32/40` (*seed* 123), `37/40` (*seed* 2024)
5. **Puncak VRAM pelatihan (Tabel 4.3):**
   - Draf dasar membulatkan `698 MB` (ResNet-34) dan `875 MB` (U-Net). Nilai di `result.json`: `697,54 MB` (`697,5 MB`) dan `874,60 MB` (`874,6 MB`). Ditulis 1 desimal (`697,5 MB` dan `874,6 MB`) sesuai sumber.
6. **Perbedaan antarperangkat (L4 Colab vs RTX 3050 lokal vs CPU kontainer):**
   - `P10T_1` (*seed* 2024): `8.112` px (`12,38%`) pada Colab L4 (`sk1_per_image.csv`/`sk2a_per_image.csv`), `8.124` px (`12,40%`) pada RTX 3050 (`sk2c_per_image.csv` $k=1,0$; selisih `12` px = `0,15%`), serta `8.129` px pada CPU Docker `woundai-backend`.
   - *Median RAE* $k=1,0$ *seed* 2024: `0,2234` (L4/`sk2a`) vs `0,2240` (RTX 3050/`sk2c`).
7. **Pembulatan Tabel 4.4–4.6:**
   - Draf dasar membulatkan Tabel 4.4, 4.5, dan 4.6 ke 3 desimal, yang seluruhnya cocok dengan nilai 4 desimal di `sk1_summary.md` dan `sk1_per_image.csv` (contoh: `0,6882` → `0,688`, `0,5083` → `0,508`).

---

## (c) Daftar Penanda `[isi]`, `[konfirmasi]`, dan `[menunggu eksperimen]`

**Yang belum terisi (wajib diisi manusia atau menunggu eksperimen berikutnya):**
1. **Subbab 4.3**: `[isi: lokasi]` (kota/tempat pengujian luring oleh penulis).
2. **Subbab 4.4**: `[isi: tanggal mulai]` pelatihan SK-1 pada Colab, dan `[isi: tanggal pengujian SK-3 sampai SK-5]`.
3. **Subbab 4.6.1**: `Lampiran [isi]` (nomor lampiran tabel rincian per *run* SK-1).
4. **Subbab 4.6.6, 4.6.7, 4.6.8 dan Subbab 4.7.6–4.7.7**: `[menunggu eksperimen]` untuk hasil dan analisis SK-3, SK-4, dan SK-5.

**Penanda draf dasar yang sudah terkonfirmasi dan diisi dari berkas/sistem lokal:**
- `[konfirmasi: jenis simpangan baku (ddof) dan sisi uji Wilcoxon]` (Subbab 4.1) → terkonfirmasi $\text{ddof} = 1$ dan *two-sided*.
- `[konfirmasi: validasi final 20 citra tanpa luka < 2%]` (Subbab 4.7.1) → dikoreksi menjadi `1` citra (`P7T_1`, `0,73%`) vs `6` citra pada data uji.
- Tabel 4.2 kolom `Penggaris pada kunjungan` (5 sel `[isi]`) → terisi dari `ml/reports/dataset_inventory_per_image.csv`.
- Tabel 4.3 `[isi: CPU, RAM, sistem operasi]` → terisi dari spesifikasi mesin pengujian (`Intel Core i7-12700H`, `RAM 16 GB (15,7 GB dapat digunakan)`, `Windows 11 Pro 64-bit`).

---

## (d) Kalimat dan Batasan Bukti yang Perlu Ditinjau Manusia

1. **Ketergantungan pengamatan pada uji statistik & korelasi:** Seluruh uji *Wilcoxon* (`N = 27`), korelasi Pearson SK-2a (`N = 27`), dan metrik longitudinal SK-2b (`N = 19` pasangan) menggunakan citra berulang atau *baseline* bersama dari 8 pasien uji. Penyebutan signifikansi di 4.7.1 dan 4.7.2 sudah ditandai sebagai bukti pendukung, bukan sampel acak independen penuh.
2. **Ukuran sampel SK-2d (`n = 3` pasien, `n = 1` perubahan jarak nyata):** Bukti manfaat koreksi kalibrasi pada foto jarak berbeda bertumpu pada satu kasus nyata (*Patient_17*), sehingga kesimpulan dibatasi pada contoh terukur dan tidak digeneralisasikan ke populasi luas maupun diklaim lebih stabil pada simulasi.
3. **Batas 40 *epoch* pada konfigurasi tanpa bobot awal (`unet_scratch` dan `resnet34_random`):** Karena beberapa *run* mencapai *epoch* terbaik pada *epoch* `35–40`, besar keunggulan bobot *ImageNet* di 4.6.1–4.7.1 berpotensi mencakup efek kecepatan konvergensi dalam jendela `40` *epoch*.
4. **Penjelasan penyebab `BatchNorm` / *fine-tuning* untuk kesamaan normalisasi (4.7.1):** Kalimat tentang penyesuaian lapisan awal dan *batch normalization* merupakan hipotesis mekanisme yang sudah dinyatakan eksplisit bahwa mekanismenya tidak diuji terpisah.
5. **Klaim pada 4.7.6 poin 1–4:** Perlu dibaca ulang bersama dosen pembimbing agar setiap jawaban terhadap rumusan masalah Bab 1.2 proporsional terhadap bukti SK-1 dan SK-2 sebelum SK-3–SK-5 dijalankan.
