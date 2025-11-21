# 🤖 Discord ADB Bot - Panduan Lengkap untuk Pemula

Bot Discord untuk automasi chat menggunakan Android Debug Bridge (ADB). Bot ini dapat mengirim pesan otomatis, memantau chat, dan membalas pesan melalui Discord.

## 📋 Daftar Isi
- [Persiapan Awal](#persiapan-awal)
- [Instalasi Software](#instalasi-software)
- [Instalasi Python & Dependencies](#instalasi-python--dependencies)
- [Konfigurasi Bot](#konfigurasi-bot)
- [Cara Menjalankan Bot](#cara-menjalankan-bot)
- [Daftar Command](#daftar-command)
- [Troubleshooting](#troubleshooting)

---

## 🎯 Persiapan Awal

### Yang Anda Butuhkan:
1. **Komputer dengan Windows** (Windows 10/11)
2. **Koneksi Internet** untuk download software
3. **Android Emulator** (LDPlayer/BlueStacks/NoxPlayer)
4. **Akun Discord** untuk bot

---

## 💻 Instalasi Software

### 1. Install Code Editor (Visual Studio Code)

**Visual Studio Code** adalah aplikasi untuk menulis dan mengedit kode.

1. Buka browser, kunjungi: https://code.visualstudio.com/
2. Klik tombol **"Download for Windows"**
3. Setelah download selesai, buka file installer (`VSCodeUserSetup-x64-*.exe`)
4. Ikuti langkah instalasi:
   - Klik **"Next"** beberapa kali
   - Centang **"Add to PATH"** (penting!)
   - Klik **"Install"**
5. Setelah selesai, klik **"Finish"**

### 2. Install Python

**Python** adalah bahasa pemrograman yang digunakan bot ini.

1. Buka browser, kunjungi: https://www.python.org/downloads/
2. Klik tombol **"Download Python 3.x.x"** (versi terbaru)
3. Buka file installer yang sudah didownload
4. **PENTING:** Centang **"Add Python to PATH"** di bagian bawah!
5. Klik **"Install Now"**
6. Tunggu hingga selesai, klik **"Close"**

**Verifikasi Instalasi Python:**
1. Tekan `Win + R`, ketik `cmd`, tekan Enter
2. Ketik: `python --version`
3. Jika muncul versi Python (contoh: `Python 3.11.0`), instalasi berhasil!

### 3. Install Android Emulator + ADB

**Emulator** adalah aplikasi untuk menjalankan Android di komputer.

#### Pilihan A: LDPlayer (Direkomendasikan)
1. Download: https://www.ldplayer.net/
2. Install seperti aplikasi biasa
3. Jalankan LDPlayer
4. ADB sudah termasuk dalam LDPlayer

#### Pilihan B: BlueStacks
1. Download: https://www.bluestacks.com/
2. Install dan jalankan
3. Download **ADB Platform Tools**: https://developer.android.com/tools/releases/platform-tools
4. Extract file ZIP ke folder `C:\adb`

**Setting ADB:**
1. Buka Command Prompt (tekan `Win + R`, ketik `cmd`)
2. Ketik: `adb devices`
3. Jika muncul daftar device, ADB berhasil terinstall!

---

## 📦 Instalasi Python & Dependencies

### 1. Buka Folder Project

1. Download atau copy folder project ini ke komputer Anda
2. Buka **Visual Studio Code**
3. Klik **File** → **Open Folder**
4. Pilih folder project (`autochat`)

### 2. Install Library Python yang Dibutuhkan

Bot ini membutuhkan beberapa library Python. Install dengan cara:

1. Di VS Code, buka **Terminal** (menu **Terminal** → **New Terminal**)
2. Copy dan paste command berikut, tekan Enter:

```bash
pip install discord.py opencv-python numpy pillow pytesseract
```

3. Tunggu hingga semua library selesai terinstall

**Penjelasan Library:**
- `discord.py` → Untuk koneksi dengan Discord
- `opencv-python` → Untuk memproses gambar/screenshot
- `numpy` → Untuk operasi matematika pada gambar
- `pillow` → Untuk manipulasi gambar
- `pytesseract` → Untuk membaca text dari gambar (OCR)

### 3. Install Tesseract OCR (Optional, untuk fitur OCR)

Jika Anda ingin menggunakan fitur baca text dari screenshot:

1. Download: https://github.com/UB-Mannheim/tesseract/wiki
2. Install Tesseract
3. Tambahkan path Tesseract ke environment variables

---

## ⚙️ Konfigurasi Bot

### 1. Buat Bot Discord

1. Buka: https://discord.com/developers/applications
2. Login dengan akun Discord Anda
3. Klik **"New Application"**
4. Beri nama bot (contoh: "ADB Bot"), klik **"Create"**
5. Di menu kiri, klik **"Bot"**
6. Klik **"Add Bot"** → **"Yes, do it!"**
7. Di bagian **Token**, klik **"Reset Token"** → **"Copy"**
8. **SIMPAN TOKEN INI!** (Jangan share ke siapa pun)

### 2. Invite Bot ke Server Discord

1. Di menu kiri, klik **"OAuth2"** → **"URL Generator"**
2. Di **Scopes**, centang: `bot`
3. Di **Bot Permissions**, centang:
   - `Send Messages`
   - `Attach Files`
   - `Read Message History`
   - `Manage Messages`
4. Copy **Generated URL** di bagian bawah
5. Paste URL ke browser, pilih server, klik **"Authorize"**

### 3. Dapatkan Channel ID

1. Buka Discord di browser/aplikasi
2. Buka server tempat bot diinvite
3. Klik kanan pada channel yang ingin digunakan
4. Klik **"Copy Channel ID"**
   - Jika tidak muncul, aktifkan **Developer Mode** di Settings → Advanced → Developer Mode

### 4. Edit File Konfigurasi

1. Buka file `app.py` di VS Code
2. Cari baris ini (sekitar baris 14-16):

```python
DEVICE_ID = "emulator-5556"
DISCORD_TOKEN = "MTQzOTUx..."
CHANNEL_ID = 1439511552758906941
```

3. Ganti dengan data Anda:
   - `DISCORD_TOKEN`: Token bot yang sudah dicopy
   - `CHANNEL_ID`: ID channel yang sudah dicopy
   - `DEVICE_ID`: ID emulator (cek dengan `adb devices`)

**Cara Cek Device ID:**
1. Buka Command Prompt/Terminal
2. Ketik: `adb devices`
3. Copy ID yang muncul (contoh: `emulator-5556` atau `127.0.0.1:5555`)

### 5. Buat File `messages.txt` dan `reply.txt`

Bot membutuhkan 2 file text:

**File: `messages.txt`** (Pesan yang akan dikirim otomatis)
```
Jasgen SDN 2-3 50K
Jasa Gencar SDN 2-3 Cepat 50K
Menerima joki SDN 2-3 murah
```

**File: `reply.txt`** (Kosongkan dulu, akan diisi otomatis)
```
(kosong)
```

Simpan kedua file di folder yang sama dengan `app.py`.

---

## 🚀 Cara Menjalankan Bot

### 1. Persiapan

1. **Jalankan Emulator** (LDPlayer/BlueStacks)
2. **Buka aplikasi chat** yang ingin di-automasi
3. **Pastikan ADB terkoneksi:**
   ```bash
   adb devices
   ```
   Harus muncul device ID Anda

### 2. Jalankan Bot

1. Buka VS Code
2. Buka Terminal (Ctrl + `)
3. Ketik command:
   ```bash
   python app.py
   ```

4. Jika berhasil, akan muncul:
   ```
   ==================================================
   🤖 Discord ADB Bot
   ==================================================
   Device ID: emulator-5556
   Text File: messages.txt
   ==================================================
   🔍 Memeriksa koneksi ADB...
   ✅ ADB terkoneksi dengan device!
   🚀 Memulai Discord Bot...
   ==================================================
   ```

### 3. Gunakan Bot di Discord

Buka Discord, ketik command di channel:

**Mulai Bot:**
```
!start
```

**Mode Loop Terbatas (50 detik):**
```
!start 50
```

**Cek Status:**
```
!status
```

---

## 📝 Daftar Command

### Command Utama

| Command | Deskripsi |
|---------|-----------|
| `!start` | Memulai bot (unlimited loop) |
| `!start [detik]` | Memulai bot dengan durasi terbatas (contoh: `!start 50`) |
| `!stop` | Menghentikan bot |
| `!pause` | Pause bot sementara |
| `!resume` | Lanjutkan bot dari pause |
| `!status` | Lihat status bot + screenshot |

### Command Mode

| Command | Deskripsi |
|---------|-----------|
| `!modechat` | Mode monitoring chat (tanpa spam) |
| `!modespam` | Kembali ke mode spam pesan otomatis |

### Command Pesan

| Command | Deskripsi |
|---------|-----------|
| `!reply [pesan]` | Balas pesan saat bot pause |
| `!setpesan [pesan]` | Ubah isi pesan spam |
| `!lihatpesan` | Lihat daftar pesan spam |
| `!setdelay [detik]` | Ubah delay antar pesan (contoh: `!setdelay 30`) |

**Contoh:**
```
!setpesan Jasgen SDN 2-3 50K|Joki cepat murah|Terima kasih
!reply Terima kasih atas pesannya!
!setdelay 15
```

### Command Grid (Klik Pesan)

| Command | Deskripsi |
|---------|-----------|
| `!click1` - `!click6` | Klik pesan nomor 1-6 dan lihat screenshot |
| `!hapus1` - `!hapus6` | Klik pesan nomor 1-6 dan hapus chat |

### Command Utility

| Command | Deskripsi |
|---------|-----------|
| `!cleanup` | Bersihkan file temporary (optimasi memory) |
| `!purge` | Hapus semua chat di channel Discord |
| `!hapuschat` | Hapus chat di emulator |
| `!bantuan` | Lihat bantuan lengkap |

---

## 🔧 Troubleshooting

### Problem: `adb devices` tidak ditemukan

**Solusi:**
1. Install ADB Platform Tools
2. Tambahkan ke PATH:
   - Tekan `Win + R`, ketik `sysdm.cpl`
   - Tab **Advanced** → **Environment Variables**
   - Pilih **Path** → **Edit** → **New**
   - Tambahkan path ADB (contoh: `C:\adb\platform-tools`)
   - Klik OK, restart Command Prompt

### Problem: Bot tidak merespon command di Discord

**Solusi:**
1. Cek token Discord sudah benar
2. Cek bot sudah diinvite ke server
3. Cek bot punya permission:
   - Send Messages
   - Attach Files
   - Read Message History

### Problem: Error "No module named 'discord'"

**Solusi:**
```bash
pip install discord.py
```

### Problem: Screenshot tidak muncul

**Solusi:**
1. Cek ADB terkoneksi: `adb devices`
2. Cek emulator sudah running
3. Restart ADB:
   ```bash
   adb kill-server
   adb start-server
   ```

### Problem: Bot berhenti sendiri

**Solusi:**
1. Cek log error di terminal
2. Pastikan `messages.txt` tidak kosong
3. Restart bot dengan `!stop` lalu `!start`

### Problem: Koordinat klik tidak tepat

**Solusi:**
1. Sesuaikan koordinat di file `app.py`
2. Gunakan `!status` untuk lihat screenshot
3. Edit koordinat sesuai posisi tombol di emulator Anda

---

## 📖 Cara Kerja Bot

### Flow Otomatis:

1. **Bot membaca `messages.txt`** → Daftar pesan yang akan dikirim
2. **Bot klik koordinat tertentu** → Buka input field di aplikasi
3. **Bot paste pesan** → Kirim text ke input field
4. **Bot klik tombol kirim** → Pesan terkirim
5. **Bot cek warna merah** → Deteksi notifikasi baru
6. **Jika ada notifikasi:**
   - Screenshot dikirim ke Discord
   - Bot pause, tunggu user reply dengan `!reply`
7. **User kirim `!reply [pesan]`** → Bot kirim balasan otomatis
8. **Loop berlanjut** → Ulangi dari step 1

### Mode Chat:

- Bot ambil screenshot setiap 10 detik
- Kirim ke Discord (auto-delete setelah 5 detik)
- User gunakan `!click1-6` untuk pilih chat
- User gunakan `!reply [pesan]` untuk balas

---

## 🛡️ Keamanan

⚠️ **JANGAN SHARE:**
- Discord Bot Token
- File `app.py` yang sudah dikonfigurasi

⚠️ **BACKUP:**
- Simpan token di tempat aman
- Backup konfigurasi secara berkala

---

## 📞 Support

Jika mengalami masalah:
1. Cek bagian **Troubleshooting** di atas
2. Pastikan semua software sudah terinstall dengan benar
3. Cek log error di terminal untuk detail masalah

---

## 📄 Lisensi

Project ini untuk keperluan edukasi dan personal use.

---

**Selamat menggunakan Discord ADB Bot! 🎉**

Jika ada pertanyaan, jangan ragu untuk bertanya!

## Command Manual

Pengguna Discord dapat mengirim balasan manual dengan:
```
!balas Halo, ini balasan manual saya
```

Bot akan:
1. Menyimpan pesan ke file `reply.txt`
2. Klik koordinat (279, 1036)
3. Paste pesan yang dikirim user

## Catatan

- Pastikan ADB sudah terinstall dan device terhubung
- Pastikan developer options dan USB debugging aktif di device
- Letakkan file `message.png` (template) di folder yang sama dengan `app.py`
