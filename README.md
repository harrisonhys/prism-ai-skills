# PRISM AI Skills — v0.1.0

Paket internal untuk mengembangkan config service PRISM melalui **Claude
Code, Codex CLI/IDE, atau Kiro CLI**. Prism Studio menjadi alat validasi
kandidat. Paket ini tidak mengandung engine, Studio binary, config production,
alias value, `.env`, maupun hak akses ke sistem lain.

Satu skill `prism-service-dev` mendukung penambahan endpoint, perubahan
pipeline/jq, diagnosis config, dan pemeriksaan kontrak melalui mock.

## Instalasi untuk teman satu tim

Ekstrak **`prism-ai-skills-0.1.0.zip`**, masuk ke folder hasil ekstraksi,
lalu jalankan salah satu:

```sh
python3 install.py --target claude
python3 install.py --target codex
python3 install.py --target kiro
```

Untuk ketiganya sekaligus:

```sh
python3 install.py --target all
```

Tidak membutuhkan dependency Python eksternal, hanya **Python 3.9+**.
`--dry-run` menampilkan tujuan tanpa menulis. Installer menolak menimpa
skill yang sudah ada; untuk upgrade, backup versi lama di luar direktori
skills, pindahkan versi lama dari direktori discovery, lalu pasang versi baru.
Tidak ada konfigurasi assistant lain yang diubah. Untuk menghapus instalasi,
hapus hanya folder `prism-service-dev` pada lokasi target.

| Target | Instalasi user | Instalasi project |
|---|---|---|
| Claude Code | `~/.claude/skills/prism-service-dev` | `.claude/skills/prism-service-dev` |
| Codex CLI/IDE | `~/.agents/skills/prism-service-dev` | `.agents/skills/prism-service-dev` |
| Kiro CLI | `~/.kiro/skills/prism-service-dev` | `.kiro/skills/prism-service-dev` |

Instalasi project memerlukan root project yang sudah ada:

```sh
python3 install.py --target all --project /path/to/feature
```

Installer `--home` hanya override lokasi home, berguna untuk uji terisolasi;
ini tidak mengganti environment HOME. Installer tidak mengikuti parent
symlink yang membuat penulisan berpindah ke lokasi lain. Buka ulang atau
refresh sesi assistant bila skill belum muncul. Pada custom agent Kiro
yang membatasi resources, tambahkan pola `skill://.kiro/skills/*/SKILL.md`
dan/atau `skill://~/.kiro/skills/*/SKILL.md` ke resources agent itu sesuai scope;
installer tidak menimpa konfigurasi custom agent.

Alternatif tanpa installer: ekstrak **`prism-service-dev-0.1.0.zip`** ke
lokasi skill assistant sehingga struktur akhirnya adalah
`.../skills/prism-service-dev/SKILL.md`. Jangan menambah satu tingkat folder
lagi. ZIP skill hanya berisi skill dan referensi, bukan installer.

## Menggunakan skill

Claude Code/Kiro CLI:

```text
/prism-service-dev Tambahkan endpoint inquiry sesuai kontrak ini. Validasi draft di Prism Studio lokal, lalu terapkan hanya endpoint yang diminta.
```

Codex CLI/IDE:

```text
$prism-service-dev Perbaiki mapping response service ini; gunakan fixture sukses dan gagal untuk validasi Prism Studio.
```

Sediakan checkout feature, kontrak request/response, payload contoh, serta
Studio lokal yang menunjuk feature tersebut. Skill mencari informasi yang
sudah ada sebelum bertanya. Ia tidak mengarang alias dan tidak melakukan
Live Run, push, atau deployment hanya karena skill diaktifkan.

Studio memerlukan `validationCapabilities.protocolVersion="1"` pada
`GET /api/env`. Versi Studio yang disertai paket source ini menyediakan
protokol tersebut; upgrade/restart jika helper menolak server lama.
Coba:

```sh
python3 /path/to/installed/prism-service-dev/scripts/studio_validate.py doctor
```

Helper mendukung jq scoped, compile, dry-run, dan mock menggunakan draft
JSON tanpa menulis ke Studio. Detail dan contoh fixture ada di
`prism-service-dev/references/studio-validation.md`. Semua output helper
berupa ringkasan; trace/secret/payload mentah tidak dicetak. Pemeriksaan
backend production dan trace collection tetap memerlukan pengujian terpisah.

Target rilis ini adalah assistant lokal CLI/IDE. ChatGPT web atau Claude
cloud tidak otomatis dapat mengakses Studio pada localhost komputer pengguna;
jalur koneksi cloud bukan bagian dari installer ini. Klarifikasi pengguna
untuk target GPT pada rilis ini: **Codex CLI/IDE**.

## Memelihara dan membangun paket dari repo

Dari root `prism-studio`:

```sh
python3 skills/build.py --sync
python3 skills/build.py --check
python3 -m unittest discover -s skills/tests -v
```

- Entry skill dan helper dipelihara di `skills/prism-service-dev`.
- Referensi bernomor dihasilkan dari `agent/`; katalog dari
  `internal/plugincatalog/plugins.json`; audit engine dari `docs/`.
  Jangan mengedit snapshot generated secara terpisah: ubah sumbernya lalu
  `--sync`. Build tanpa `--sync` menolak snapshot yang tertinggal.
- Hasil: dua ZIP dan `SHA256SUMS` di `skills/dist/`. Build hanya mengambil
  file yang di-allowlist; isi checkout/secret tidak disapu rekursif.
- `release.json` dalam skill mencatat versi, baseline engine, dan checksum
  setiap file. Snapshot baseline bukan klaim versi production.
- Distribusikan ZIP bundle dan checksumnya melalui kanal internal tim yang
  disepakati. Paket belum dipublikasikan ke registry atau repo publik.

## Acuan format assistant

Lokasi dan format diperiksa pada **18 November 2026** melalui dokumentasi
resmi: [Claude Code skills](https://code.claude.com/docs/en/skills),
[Codex skills](https://learn.chatgpt.com/docs/build-skills), dan
[Kiro Agent Skills](https://kiro.dev/docs/skills/). Dukungan format/folder
bukan bukti pengujian aktivasi di tiap produk. Bukti pengujian paket dan
helper dicatat di `docs/testing/prism-service-skill.tdd.md` pada source repo.
