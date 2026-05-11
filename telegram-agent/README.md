# Telegram AI Agent

Bot Telegram serbaguna yang bisa diajak ngobrol pakai AI sekaligus jadi manajer tugas pribadi kamu. Bot ini menyimpan task di SQLite lokal dan mengirim pengingat otomatis saat task jatuh tempo.

## Fitur

- Chat AI dalam Bahasa Indonesia (OpenAI Chat Completions) dengan riwayat percakapan per pengguna.
- Manajer tugas lewat perintah Telegram: tambah, lihat, tandai selesai, hapus.
- Parser waktu natural yang mengerti frasa seperti `besok jam 5 sore`, `dalam 2 jam`, atau `2025-12-25 09:30`.
- Pengingat otomatis yang dikirim sebagai DM saat task jatuh tempo (dijadwalkan pakai APScheduler).
- Penyimpanan lokal di file SQLite, tidak perlu database eksternal.

## Persyaratan

- Python 3.11 atau lebih baru.
- Akses internet untuk memanggil API Telegram dan OpenAI.
- Akun Telegram dan akun OpenAI yang aktif.

## Cara dapetin Telegram Bot Token

1. Buka Telegram lalu cari akun [@BotFather](https://t.me/BotFather).
2. Kirim perintah `/newbot`.
3. Ikuti prompt untuk memberi nama bot dan username (username harus berakhiran `bot`).
4. BotFather akan mengirim token berbentuk `123456789:ABC...`. Salin token tersebut dan simpan sebagai nilai `TELEGRAM_BOT_TOKEN`.

## Cara dapetin OpenAI API Key

1. Buka halaman [OpenAI API Keys](https://platform.openai.com/api-keys).
2. Login (atau daftar) dengan akun OpenAI kamu.
3. Klik tombol **Create new secret key**, beri nama, lalu **Create**.
4. Salin key yang muncul (hanya ditampilkan sekali) dan simpan sebagai nilai `OPENAI_API_KEY`.

## Setup

```bash
git clone <url-repo>
cd telegram-agent
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env, isi TELEGRAM_BOT_TOKEN dan OPENAI_API_KEY
```

Variabel yang tersedia di `.env`:

| Variabel | Wajib | Default | Keterangan |
| --- | --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | ya | - | Token dari BotFather. |
| `OPENAI_API_KEY` | ya | - | API key OpenAI. |
| `OPENAI_MODEL` | tidak | `gpt-4o-mini` | Model chat completions yang dipakai. |
| `DATABASE_PATH` | tidak | `tasks.db` | Lokasi file SQLite. |
| `DEFAULT_TIMEZONE` | tidak | `Asia/Jakarta` | Zona waktu IANA untuk parser waktu dan format pengingat. |

## Menjalankan bot

Pastikan virtualenv aktif, lalu:

```bash
python -m src.main
```

Bot akan melakukan long polling ke Telegram. Tekan `Ctrl+C` untuk berhenti.

## Daftar Command

| Command | Keterangan |
| --- | --- |
| `/start` | Pesan sambutan dan daftar perintah. |
| `/help` | Sama dengan `/start`, menampilkan bantuan. |
| `/addtask <deskripsi>` | Menambah task baru. Boleh mencantumkan waktu di akhir deskripsi. |
| `/listtasks` | Menampilkan semua task yang masih aktif beserta id-nya. |
| `/donetask <id>` | Menandai task dengan id tertentu sebagai selesai. |
| `/deltask <id>` | Menghapus task dengan id tertentu. |
| `/clear` | Menghapus riwayat percakapan AI untuk pengguna saat ini. |

Selain perintah di atas, pesan teks biasa akan langsung diteruskan ke AI untuk dijawab.

## Contoh penggunaan `/addtask`

```
/addtask beli kopi besok jam 5 sore
/addtask meeting 2025-12-25 09:30
/addtask panggil ibu dalam 2 jam
/addtask baca buku
```

Contoh terakhir tidak memiliki waktu, sehingga task disimpan tanpa jatuh tempo.

## Menjalankan test

Test suite tidak memanggil API Telegram atau OpenAI yang asli, jadi aman dijalankan offline.

```bash
pytest tests/ -v
```

## Struktur folder

```
telegram-agent/
  README.md
  requirements.txt
  .env.example
  .gitignore
  pytest.ini
  src/
    __init__.py
    config.py
    main.py
    db/
      __init__.py
      schema.sql
    services/
      __init__.py
      ai.py
      parser.py
      scheduler.py
      tasks.py
    handlers/
      __init__.py
      chat.py
      commands.py
  tests/
    __init__.py
    test_parser.py
    test_smoke.py
    test_tasks.py
```
