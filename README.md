# Toko Daring CKKS
Aplikasi simulasi transaksi toko daring yang menerapkan Fully Homomorphic Encryption (FHE) skema Cheon-Kim-Kim-Song (CKKS) untuk menjaga kerahasiaan saldo, nominal pengisian, kuantitas, tagihan, dan metadata transaksi. Pembangkitan kunci, penyimpanan kunci rahasia, serta proses enkripsi dan dekripsi sepenuhnya berjalan pada klien lokal, server memproses perhitungan tagihan dan pembaruan saldo langsung di atas ciphertext melalui layanan REST API (Activate, CheckBalance, Topup, Transact, GetTransact) tanpa pernah mengakses nilai asli maupun kunci privat pengguna.

## Teknologi
| Kategori | Teknologi |
| :--- | :--- |
| Bahasa | Python |
| Konfigurasi | TOML |
| Penyimpanan | SQLite (server), JSON (client) |
| Web | HTML, CSS, JavaScript |
| Framework | FastAPI, Uvicorn |
| Dokumentasi API | OpenAPI (dibangkitkan FastAPI), Redoc |
| Pengujian | pytest |

## Dependensi
| Pustaka | Versi |
| :--- | :--- |
| `tenseal` | 0.3.18 |
| `numpy` | 2.5.5 |
| `fastapi` | 0.165.0 |
| `uvicorn` | 0.54.0 |
| `pytest` | 9.2.0 |
| stdlib | 3.12 |

## Penggunaan
### Instalasi
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Menjalankan
Server toko dan klien lokal dijalankan pada dua terminal terpisah dari root repositori.
```
python -m uvicorn server.app:app --port 8000
python -m uvicorn client.web:app --port 8001
```
Buka http://127.0.0.1:8001 pada browser. Kunci rahasia hanya disimpan dan diproses oleh klien lokal, server toko hanya menerima context publik dan ciphertext.

| Variabel lingkungan | Default | Keterangan |
| :--- | :--- | :--- |
| `SHOP_DB` | `server/shop.db` | Berkas SQLite server toko |
| `SHOP_URL` | `http://127.0.0.1:8000` | Alamat server toko yang dipakai klien |
| `CLIENT_DATA` | `client_data/` | Folder kunci dan data akun klien |

### Alur
1. **Akun**: buat akun baru (User ID berisi huruf, angka, `_`, atau `-`, lalu pilih profil CKKS) untuk membangkitkan `params.bin`, `secret.key`, `public.key`, dan `relin.key`, atau buka akun lama tanpa membangkitkan kunci baru.
2. **Activate di server**: mengirim context publik tanpa kunci privat beserta saldo awal Enc(0). Cukup dilakukan sekali per akun.
3. **Saldo**: menampilkan saldo hasil dekripsi di samping pratinjau ciphertext Base64. Saldo negatif ditandai merah.
4. **Topup**: nominal dienkripsi di klien lalu ditambahkan ke saldo terenkripsi oleh server.
5. **Belanja**: pilih produk, kuantitas, dan kode diskon. Kuantitas dan metadata `[ID produk, kuantitas, ID diskon]` dikirim terenkripsi, tagihan dihitung server atas ciphertext.
6. **Riwayat**: daftar transaksi dengan tagihan dan metadata yang didekripsi di klien.
7. **Ekspor/Impor kunci**: ekspor menghasilkan zip berisi keempat berkas kunci, `account.json`, dan `ids.json` (pemetaan kode produk dan diskon ke angka). Zip ini memuat kunci privat sehingga tidak boleh dibagikan. Impor zip pada klien lain untuk memakai akun yang sama tanpa Activate ulang.

Untuk mencoba impor pada satu perangkat, jalankan klien lokal kedua dengan folder data berbeda.
```
set CLIENT_DATA=%TEMP%\device2
python -m uvicorn client.web:app --port 8002
```

## REST API
Server toko berjalan pada `http://127.0.0.1:8000` dan menyediakan lima layanan. Data dikirim sebagai JSON (POST) atau query URL (GET), dan seluruh ciphertext serta context publik dikodekan sebagai string Base64.

| Layanan | Metode dan Path | Status Berhasil |
| :--- | :--- | :--- |
| Activate | `POST /activate` | 201 Created |
| CheckBalance | `GET /balance` | 200 OK |
| Topup | `POST /topup` | 200 OK |
| Transact | `POST /transact` | 201 Created |
| GetTransact | `GET /transactions` | 200 OK |

Permintaan yang gagal dijawab dengan `{"error": "<pesan>"}`, yaitu `400` untuk muatan atau ciphertext tidak valid, produk atau kode diskon tidak dikenal, dan akun yang sudah diaktifkan, serta `404` untuk akun yang belum diaktifkan. Produk yang tersedia adalah `P001` (12500), `P002` (5000), dan `P003` (75000), dengan kode diskon `DISKON10` (10%), `POTONG500` (500), dan `COMBO` (10% dan 500).

### Dokumentasi API
Dokumentasi lengkap (masukan, keluaran, tipe data, contoh, dan status galat) dihasilkan FastAPI dalam format OpenAPI dan ditampilkan dengan Redoc, tersedia pada https://iqbalhaidr.github.io/Tubes4-Kriptografi/. Berkasnya ada pada `docs/api/`. Setelah mengubah endpoint pada `server/app.py`, perbarui `openapi.json` dengan menjalankan perintah berikut dari root repositori.
```
python -m server.export_openapi
```

## Pengujian
Pengujian dijalankan dari root repositori untuk kedua profil CKKS (`p8192` dan `p16384`). Skrip yang membutuhkan server menyalakannya sendiri dengan basis data sementara.

| Perintah | Yang dijalankan |
| :--- | :--- |
| `python -m tests.scripts.run_all` | Tes pytest, skenario U01 sampai U10, akurasi, dan SIMD batching |
| `python -m tests.scripts.run_all --perf` | Semua di atas, ditambah pengujian performa |
| `python -m tests.scripts.run_all u03 u05` | Hanya langkah yang disebut (`pytest`, `u01` sampai `u10`, `accuracy`, `simd`, `perf_server`, `perf_client`, `perf_simd`) |

Hasil skenario dan performa tersimpan sebagai CSV pada `tests/results/`.

Catatan:
- Status `OK` pada runner berarti skrip selesai dan CSV tertulis. Hasil pemeriksaan dibaca dari kolom `passed` atau `within_tol`, dan sebagian CSV memuat nilai `False` yang disengaja (U07, U09, `accuracy`, dan `simd`).
- `perf_server.py` hanya dapat dijalankan di Linux karena membaca `/proc/cpuinfo`.

## Kontributor
| NIM | Nama | 
|-----|------|
| 13523023 | Muhammad Aufa Farabi |
| 13523025 | Joel Hotlan Haris Siahaan |
| 13523111 | Muhammad Iqbal Haidar |