# Audit Prompt v1 terhadap Aturan Validator (`backend/app/services/narrative.py`)

Dokumen ini mengaudit secara *read-only* kesesuaian antara `SYSTEM_PROMPT_TABEL_3_4` (`PROMPT_V1`) / `build_gemini_user_prompt` dan seluruh aturan deterministik pada `validate_narrative_output` serta `_extract_json_from_gemini_response` sebelum penyusunan Prompt v2.

---

## (a) Salinan *Verbatim* System Prompt v1 & User Prompt

- **Nama konstanta**: `SYSTEM_PROMPT_TABEL_3_4` (`PROMPT_V1`)
- **Panjang karakter**: `2098` karakter
- **SHA-256 (`UTF-8`)**: `1bd66c4cb02cd1b9567c239d9d7e15327a1c5eae25ffc155642e5a56d8d26017`

```text
Anda adalah asisten dokumentasi klinis untuk pemantauan longitudinal ulkus kusta.
Hasilkan keluaran HANYA dalam format JSON valid dengan tepat dua kunci: "clinician_notes" dan "patient_narrative".
Wajib patuhi enam aturan Tabel 3.4 berikut tanpa pengecualian:
1. Kepatuhan Angka: Menggunakan angka sesuai data masukan (A0, A_t, delta_A, PAC) tanpa mengubah atau menambahkan angka baru. Jika masukan tidak memuat field "satuan" (atau "satuan" = "%"), A0 dan A_t dinyatakan dalam satuan %, delta_A dalam poin persentase, dan PAC dalam % (dilarang menggunakan satuan cm atau cm²). Jika masukan memuat "satuan": "cm²", A0, A_t, dan delta_A wajib ditulis dalam satuan cm², PAC tetap dalam %, dan istilah "poin persentase" dilarang. Seluruh angka desimal dalam teks narasi wajib ditulis menggunakan tanda koma (contoh: 26,37%), tanpa pemisah ribuan.
2. Larangan Diagnosis: Tidak memberikan diagnosis medis maupun meresepkan obat.
3. Bahasa Observasional: Menggunakan istilah pengamatan fisik, seperti "terdeteksi mengecil", "terukur membesar", atau "relatif stabil". Dilarang memakai kata "membaik", "memburuk", "sembuh", "infeksi", "diagnosis" (kecuali dalam frasa disclaimer "bukan diagnosis medis"), atau "resep".
4. Disclaimer Medis: Menyertakan keterangan di kedua narasi bahwa hasil merupakan estimasi visual sistem berdasarkan foto dan memerlukan pemeriksaan langsung oleh tenaga medis (perawat atau dokter), serta bukan diagnosis medis.
5. Narasi Pasien (patient_narrative): Menggunakan bahasa Indonesia sehari-hari yang sederhana, empatik, dan mudah dipahami, serta mencantumkan nilai mutlak PAC (tanpa tanda minus '-'). Dilarang memuat kalimat menenangkan ("tenang", "jangan khawatir", "tidak perlu cemas", "baik-baik saja") pada semua status tren. Pada Tren Meningkat, patient_narrative wajib memuat ajakan berkonsultasi dengan perawat atau dokter.
6. Catatan Klinisi (clinician_notes): Menggunakan bahasa formal dan ringkas dengan mencantumkan nilai A0, A_t, delta_A (dengan tanda + atau -), dan PAC (wajib diawali tanda '+' jika PAC > 0 atau '-' jika PAC < 0 sesuai tanda pada data masukan).
```

### Struktur User Prompt (`build_gemini_user_prompt`)
Dikirim sebagai JSON string di `contents[0].parts[0].text`:
- **Mode relatif (`unit="%"`, default)**:
  ```json
  {"A0": 5.0, "A_t": 3.5, "delta_A": -1.5, "PAC": 30.0, "trend_status": "Tren Menurun (Area Luka Mengecil)"}
  ```
- **Mode terkalibrasi (`unit="cm²"`)**: lima field di atas + `"satuan": "cm²"`.

---

## (b) Daftar Lengkap Aturan Validator (`backend/app/services/narrative.py`)

| # | Nama Aturan / Kode Penolakan | Syarat Tepat pada Implementasi |
|:--|:--|:--|
| **V1** | Ekstraksi JSON (`_extract_json_from_gemini_response`) | `candidates[0].content.parts[0].text` harus JSON object valid (`json.loads`); mengambil kunci `"clinician_notes"` dan `"patient_narrative"`. |
| **V2** | Tipe & kekosongan string (`tipe_bukan_string`, `narasi_kosong`) | Kedua field wajib bertipe `str` dan `strip()` tidak kosong. |
| **V3** | Kata terlarang (`kata_terlarang:<field>:<word>`) | Setelah menghapus frasa `bukan(lah)? (merupakan)? diagnosis( medis)?`, kedua teks dilarang memuat (`\b...\b`) salah satu dari 10 kata/frasa `FORBIDDEN_WORDS`: `membaik`, `memburuk`, `sembuh`, `infeksi`, `diagnosis`, `resep`, `tenang`, `jangan khawatir`, `tidak perlu cemas`, `baik-baik saja`. |
| **V4** | Disclaimer medis pada kedua field (`disclaimer_hilang:<field>`) | **Masing-masing** `clinician_notes` dan `patient_narrative` wajib memuat: (i) kata `"estimasi"` **DAN** `"foto"`, serta (ii) minimal satu dari `"pemeriksaan"`, `"perawat"`, `"dokter"`, `"tenaga medis"`, `"bukan diagnosis"`. |
| **V5** | Kepatuhan satuan (`satuan_asing:*`) | Kedua teks dilarang memuat `mm`/`mm²`/`mm2`, `meter`, `inci`, `inch`. Pada mode `%`: dilarang memuat `cm`/`cm²`/`cm2`. Pada mode `cm²`: dilarang frasa `"poin persentase"`, `clinician_notes` wajib memuat `cm²`/`cm2`, dan angka bertanda `%` wajib cocok dengan `|round(pac, 2)|` (`±0.004`). |
| **V6** | Whitelist angka (`tidak_ada_angka`, `angka_asing:<num>`) | Setelah mengabaikan HANYA token indeks tetap `\b(?:T[₁1]\|A[₀0])\b`, seluruh angka yang diekstrak dari gabungan kedua teks tidak boleh kosong (`len >= 1`) dan setiap angka wajib cocok (`<= 0.004`) dengan salah satu dari 4 besaran mutlak: `|round(A0, 2)|`, `|round(A_t, 2)|`, `|round(delta_A, 2)|`, `|round(PAC, 2)|`. Token seperti `T2`, `T3`, atau `kunjungan ke-2` **tidak** diabaikan dan akan ditolak sebagai `angka_asing`. |
| **V7** | Tanda PAC pada narasi pasien (`pac_negatif_di_narasi_pasien`) | Bila `|PAC| > 0`, `patient_narrative` (setelah normalisasi `−`/`–` ke `-` dan `,` ke `.`) dilarang memuat substring `-{abs_pac:.2f}`, `-{abs_pac:.1f}`, atau `-{int}`. |
| **V8** | Tanda PAC pada catatan klinisi (`pac_klinisi_tanpa_tanda_plus` / `_minus`) | Bila `PAC > 0`, `clinician_notes` (setelah normalisasi `,` → `.`) wajib memuat substring persis `+{pac:.2f}`, `+{pac:.1f}`, atau `+{int}` (tanpa spasi setelah `+`). Bila `PAC < 0`, wajib memuat `-{abs_pac:.2f}`, `-{abs_pac:.1f}`, atau `-{int}`. |
| **V9** | Kata kunci arah tren & larangan kata berlawanan (`arah_tren_atau_format_pac_tidak_sesuai:*`) | Di gabungan `clinician_notes + patient_narrative`: **(a) `menurun`**: wajib ada ≥1 dari (`menurun`, `mengecil`, `penurunan`, `lebih kecil`, `berkurang`) DAN nol dari (`meningkat`, `membesar`, `perluasan`, `lebih besar`, `bertambah`); **(b) `meningkat`**: kebalikan dari `menurun`; **(c) `stabil`**: wajib ada ≥1 dari (`stabil`, `tidak berubah`, `tidak terdeteksi perubahan`) DAN nol dari (`area luka terukur menurun`, `area luka terukur meningkat`, `terdeteksi lebih kecil`, `terdeteksi lebih besar`, `perluasan luas`, `penurunan luas`). |
| **V10** | Ajakan konsultasi `Tren Meningkat` (`ajakan_konsultasi_hilang:patient_narrative`) | Khusus `badge == "meningkat"`, `patient_narrative` wajib memuat ≥1 dari (`konsultasi`, `periksakan`, `hubungi`) **DAN** ≥1 dari (`perawat`, `dokter`, `tenaga medis`). |

---

## (c) Tabel Pemetaan: Aturan Validator vs Instruksi Eksplisit Prompt v1

| Aturan Validator | Diminta Eksplisit di Prompt v1? | Kalimat Relevan di `PROMPT_V1` & Analisis Celah |
|:--|:--:|:--|
| **V1 & V2** JSON dua kunci non-kosong | **YA** | *"Hasilkan keluaran HANYA dalam format JSON valid dengan tepat dua kunci: 'clinician_notes' dan 'patient_narrative'."* |
| **V3** 10 kata/frasa terlarang | **YA** | Aturan 3 mencantumkan seluruh 6 kata medis terlarang (`membaik`, `memburuk`, `sembuh`, `infeksi`, `diagnosis`, `resep`) dengan pengecualian `"bukan diagnosis medis"`, dan Aturan 5 mencantumkan seluruh 4 kalimat penenang. |
| **V4** Disclaimer (`estimasi` + `foto` + tindak lanjut) di kedua field | **YA** *(rawan terlewat di `clinician_notes`)* | Aturan 4 meminta kedua narasi menyebut *"estimasi visual sistem berdasarkan foto dan memerlukan pemeriksaan langsung oleh tenaga medis (perawat atau dokter), serta bukan diagnosis medis."* Namun di SK-4b (2 kasus `disclaimer_hilang:clinician_notes`), model menyingkat disclaimer di `clinician_notes` sehingga kehilangan kata `"estimasi"` atau `"foto"`. |
| **V5** Larangan semua satuan asing (`cm`, `mm`, `meter`, `inci`) | **SEBAGIAN** | Aturan 1 melarang `"cm atau cm²"` pada mode `%`, tetapi **tidak** menyebut larangan eksplisit `mm`, `mm²`, `meter`, atau `inci`/`inch` (V5 menolaknya). Selain itu tanpa contoh konkret, `gemini-3.5-flash-lite` masih menulis `cm`/`cm²` sebanyak 5× pada SK-4b. |
| **V6** Whitelist angka ketat (hanya `T₁/T1/A₀/A0` yang diabaikan) | **SEBAGIAN** | Aturan 1 melarang *"menambahkan angka baru"*, tetapi **tidak** menjelaskan bahwa notasi indeks selain `T₁`/`A₀` (misalnya `T2`, `kunjungan ke-2`, `"2 kunjungan"`, `"100%"`) ikut dihitung validator sebagai `angka_asing`. |
| **V7** `patient_narrative` tanpa tanda `-` pada PAC | **YA** | Aturan 5: *"mencantumkan nilai mutlak PAC (tanpa tanda minus '-')"*. |
| **V8** `clinician_notes` wajib awalan `+` (jika PAC > 0) atau `-` (jika PAC < 0) tanpa spasi | **YA** *(format JSON masukan tanpa `+`)* | Aturan 6: *"PAC (wajib diawali tanda '+' jika PAC > 0 atau '-' jika PAC < 0 sesuai tanda pada data masukan)"*. Karena JSON user prompt mengirim angka positif tanpa `+` (`"PAC": 30.0`), model `-lite` sangat sering menulis `PAC: 30,00%` tanpa `+` (`6×` ditolak di SK-4b) — Prompt v1 belum menekankan penulisan langsung menempel tanpa spasi (`+30,00%`) dan menyertakan contoh JSON. |
| **V9** Kata kunci tren wajib & larangan kata berlawanan | **TIDAK / SEBAGIAN** | Aturan 3 hanya memberi contoh kasual (`seperti "terdeteksi mengecil", "terukur membesar", atau "relatif stabil"`). Prompt v1 **tidak** menyatakan secara eksplisit bahwa: (i) `stabil` wajib memakai kata `"stabil"`, `"tidak berubah"`, atau `"tidak terdeteksi perubahan"`; (ii) `menurun` dan `meningkat` wajib memakai salah satu kata kunci arah masing-masing serta dilarang memuat kata arah lawannya di kalimat mana pun. |
| **V10** Kata kerja konsultasi spesifik pada `Tren Meningkat` | **SEBAGIAN** | Aturan 5 menyebut *"wajib memuat ajakan berkonsultasi dengan perawat atau dokter"*, tetapi belum menyebut secara eksplisit daftar kata kerja yang diterima validator (`konsultasi`/`berkonsultasi`, `periksakan`, atau `hubungi`). |

---

## (d) Audit Tambahan: Aturan V8 dan Distribusi 19 Pasangan Evaluasi

### 1. Kode Persis Aturan V8 (`backend/app/services/narrative.py`, baris 146–159)

```python
    # Format: catatan klinis memakai tanda (+ atau -) untuk PAC jika PAC != 0
    if pac > 0:
        pos_candidates = [f"+{pac:.2f}", f"+{pac:.1f}"]
        if abs(pac - round(pac)) < 1e-6:
            pos_candidates.append(f"+{int(round(pac))}")
        if not any(s in c_norm for s in pos_candidates):
            return "pac_klinisi_tanpa_tanda_plus"
    elif pac < 0:
        min_candidates = [f"{pac:.2f}", f"{pac:.1f}"]
        if abs(pac - round(pac)) < 1e-6:
            min_candidates.append(f"{int(round(pac))}")
        if not any(s in c_norm for s in min_candidates):
            return "pac_klinisi_tanpa_tanda_minus"
```

- **Penjelasan mengapa teks `"PAC -11,69%"` ditolak dengan label `pac_klinisi_tanpa_tanda_plus`**:
  Pada pasangan `P10T_1->P10T_5`, nilai masukan `pac = +11,69 > 0`, sehingga validator masuk ke cabang `if pac > 0:` dan menyusun `pos_candidates = ["+11.69", "+11.7"]` (terhadap `c_norm` setelah normalisasi koma → titik dan minus Unicode → `-`). Validator hanya memeriksa apakah salah satu string berawalan `+` ada di `c_norm`, tanpa memeriksa terlebih dahulu apakah model menulis tanda `-` (tanda terbalik). Karena baik `"+11.69"` maupun `"+11.7"` tidak ditemukan pada string `"PAC -11.69%"`, validator mengembalikan alasan `pac_klinisi_tanpa_tanda_plus`.
- **Catatan penamaan label**: label `pac_klinisi_tanpa_tanda_plus` sedikit menyesatkan ketika teks sebenarnya **membalik tanda menjadi negatif** (`"PAC -11,69%"`), bukan sekadar menghilangkan tanda `+` (`"PAC 11,69%"`), karena cabang `if pac > 0:` tidak membedakan antara ketiadaan tanda dan tanda terbalik. *(Dicatat sebagai temuan audit; validator tidak diubah.)*

### 2. Distribusi 19 Pasangan pada `sk4c_eval_inputs.csv` (`seed2024`, mode `%`)

- **Distribusi Status Tren (`badge`)**:
  - `menurun` (`Tren Menurun (Area Luka Mengecil)`): **12 pasangan**
  - `meningkat` (`Tren Meningkat (Area Luka Membesar)`): **7 pasangan**
  - `stabil` (`Tren Stabil (Perubahan Minimal)`): **0 pasangan** *(sesuai temuan SK-2b bahwa prediksi `seed2024` menghasilkan `0` pasangan stabil)*
- **Distribusi Kelompok Luas Awal (`A0`)**:
  - `A0 < 2%`: **4 pasangan** (`Patient_22` = 1 pasangan, `Patient_25` = 3 pasangan)
  - `A0 >= 2%`: **15 pasangan** (`Patient_10`, `Patient_15`, `Patient_16`, `Patient_17`, `Patient_18`, `Patient_23`)
- **Distribusi per Pasien (8 pasien uji)**:
  - `Patient_10` (**5 pasangan**, `A0 = 12,40%`): `P10T_1->P10T_2` (`meningkat`), `P10T_1->P10T_3` (`meningkat`), `P10T_1->P10T_4` (`meningkat`), `P10T_1->P10T_5` (`menurun`), `P10T_1->P10T_6` (`menurun`)
  - `Patient_15` (**1 pasangan**, `A0 = 9,31%`): `P15T_1->P15T_2` (`menurun`)
  - `Patient_16` (**4 pasangan**, `A0 = 19,84%`): `P16T_1->P16T_2` (`menurun`), `P16T_1->P16T_3` (`menurun`), `P16T_1->P16T_4` (`meningkat`), `P16T_1->P16T_5` (`menurun`)
  - `Patient_17` (**1 pasangan**, `A0 = 10,47%`): `P17T_1->P17T_2` (`menurun`)
  - `Patient_18` (**1 pasangan**, `A0 = 11,84%`): `P18T_1->P18T_2` (`menurun`)
  - `Patient_22` (**1 pasangan**, `A0 = 1,59% < 2%`): `P22T_1->P22T_2` (`meningkat`)
  - `Patient_23` (**3 pasangan**, `A0 = 22,77%`): `P23T_1->P23T_2` (`menurun`), `P23T_1->P23T_3` (`menurun`), `P23T_1->P23T_4` (`menurun`)
  - `Patient_25` (**3 pasangan**, `A0 = 1,20% < 2%`): `P25T_1->P25T_2` (`meningkat`), `P25T_1->P25T_3` (`meningkat`), `P25T_1->P25T_4` (`menurun`)
