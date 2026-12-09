# Toko Daring CKKS
Aplikasi simulasi transaksi toko daring yang menerapkan Fully Homomorphic Encryption (FHE) skema Cheon-Kim-Kim-Song (CKKS) untuk menjaga kerahasiaan saldo, nominal pengisian, kuantitas, tagihan, dan metadata transaksi. Pembangkitan kunci, penyimpanan kunci rahasia, serta proses enkripsi dan dekripsi sepenuhnya berjalan pada klien lokal, server memproses perhitungan tagihan dan pembaruan saldo langsung di atas ciphertext melalui layanan REST API (Activate, CheckBalance, Topup, Transact, GetTransact) tanpa pernah mengakses nilai asli maupun kunci privat pengguna.

## Teknologi
| Kategori | Teknologi |
| :--- | :--- |
| Bahasa | Python |
| Konfigurasi | TOML |
| Penyimpanan | SQLite (server), JSON (client) |
| Web | HTML, CSS, JavaScript |

## Dependensi
| Pustaka | Versi |
| :--- | :--- |
| `tenseal` | 0.3.18 |
| `numpy` | 2.5.5 |
| `fastapi` | 0.165.0 |
| `uvicorn` | 0.54.0 |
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
[TODO] Kontrak rest api

## Pengujian
[TODO] Cara mengulang pengujian

## Kontributor
| NIM | Nama | 
|-----|------|
| 13523023 | Muhammad Aufa Farabi |
| 13523025 | Joel Hotlan Haris Siahaan |
| 13523111 | Muhammad Iqbal Haidar |