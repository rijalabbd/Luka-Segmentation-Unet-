# SK-4e Banding Provider: API Google Resmi vs Gateway Wize (`H2_t03`, 6×2)

- **Konfigurasi terkunci**: `H2_t03` (`prompt_sha256 = f2ef28057d3a8a986858e157c4d56af434bde5b2f72689c2c020a2511d05d177`, `fewshot_sha256 = 9c0b76dd8aa3b9612607a5c5cac643fa571af65aba39c1fcc2bea10b53c0c1bb`), Validator v3 (`re.IGNORECASE` aktif), `T = 0,3`, `timeout = 10 dtk`, `0` retry, jeda `1 dtk` selang-seling A lalu B per kasus.
- **Model diminta**:
  - **Provider A (API Google resmi)**: `gemini-3.5-flash-lite` (dilaporkan respons: `gemini-3.5-flash-lite`).
  - **Provider B (Gateway Wize — *via gateway pihak ketiga, identitas model tidak terverifikasi*)**: `gemini-3.5-flash-lite` tidak tersedia pada katalog `GET /v1/models` WizeRouter, sehingga diminta `wz/deepseek-v4-flash` (`reasoning_effort="none"`).
- **Data mentah**: [`sk4e_provider_compare.csv`](sk4e_provider_compare.csv).

## Tabel Hasil 6×2

| # | Kasus | Status Tren | Sintetis | Provider | Model Diminta | Model Dilaporkan | Status | Latensi (ms) | Token Keluar | Lolos v3 | Error Angka/Tanda/Satuan | Kemiripan A vs B / Pembuka Pasien Sama |
|---:|---|---|---|---|---|---|---|---:|---:|---|---|---|
| 1 | `P10T_1->P10T_6` | `menurun` | Tidak | **A (Google)** | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `ok` | 3684,44 | 131 | **Ya** | `0` | `N/A` *(B gagal `502`)* |
| 1 | `P10T_1->P10T_6` | `menurun` | Tidak | **B (Wize)** | `wz/deepseek-v4-flash` | `—` | `lain:http_502` | 123,15 | `—` | Tidak | `—` | `N/A` |
| 2 | `P18T_1->P18T_2` | `menurun` | Tidak | **A (Google)** | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `ok` | 3878,42 | 124 | **Ya** | `0` | `N/A` *(B gagal `502`)* |
| 2 | `P18T_1->P18T_2` | `menurun` | Tidak | **B (Wize)** | `wz/deepseek-v4-flash` | `—` | `lain:http_502` | 166,56 | `—` | Tidak | `—` | `N/A` |
| 3 | `P10T_1->P10T_2` | `meningkat` | Tidak | **A (Google)** | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `ok` | 2849,30 | 136 | **Ya** | `0` | `N/A` *(B gagal `502`)* |
| 3 | `P10T_1->P10T_2` | `meningkat` | Tidak | **B (Wize)** | `wz/deepseek-v4-flash` | `—` | `lain:http_502` | 67,51 | `—` | Tidak | `—` | `N/A` |
| 4 | `P22T_1->P22T_2` | `meningkat` (`<2%`) | Tidak | **A (Google)** | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `ok` | 3926,86 | 127 | **Ya** | `0` | `N/A` *(B gagal `502`)* |
| 4 | `P22T_1->P22T_2` | `meningkat` (`<2%`) | Tidak | **B (Wize)** | `wz/deepseek-v4-flash` | `—` | `lain:http_502` | 136,10 | `—` | Tidak | `—` | `N/A` |
| 5 | `SYN_STAB_1` | `stabil` | **SINTETIS** | **A (Google)** | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `ok` | 3458,68 | 139 | **Ya** | `0` | `N/A` *(B gagal `502`)* |
| 5 | `SYN_STAB_1` | `stabil` | **SINTETIS** | **B (Wize)** | `wz/deepseek-v4-flash` | `—` | `lain:http_502` | 196,71 | `—` | Tidak | `—` | `N/A` |
| 6 | `SYN_STAB_4` | `stabil` | **SINTETIS** | **A (Google)** | `gemini-3.5-flash-lite` | `gemini-3.5-flash-lite` | `ok` | 1242,07 | 139 | **Ya** | `0` | `N/A` *(B gagal `502`)* |
| 6 | `SYN_STAB_4` | `stabil` | **SINTETIS** | **B (Wize)** | `wz/deepseek-v4-flash` | `—` | `lain:http_502` | 49,49 | `—` | Tidak | `—` | `N/A` |

## Catatan Pelaporan Apa Adanya (`n = 6`, tanpa kesimpulan kualitas)
- **Provider A (API Google resmi)**: `6/6` dijawab `ok` (`1242–3927 ms`, `124–139` token keluar), `6/6` lolos Validator v3 dengan `0` kesalahan angka/tanda/satuan.
- **Provider B (Gateway Wize)**: `0/6` dijawab (`6/6` gagal `HTTP 502` `wz_upstream_busy`: `"Server sedang sibuk. Silakan ulangi request Anda."`), satu putaran tanpa retry sesuai instruksi.
- Karena tidak ada kasus yang dijawab oleh kedua provider sekaligus (`0/6`), kemiripan teks A vs B dan kesamaan pembuka narasi pasien tidak dapat dihitung.
