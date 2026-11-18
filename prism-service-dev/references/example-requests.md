# Contoh penggunaan skill

Claude Code dan Kiro CLI: `/prism-service-dev`.
Codex CLI/IDE: `$prism-service-dev` (atau pilih melalui `/skills`).
Nama folder harus tetap `prism-service-dev` setelah instalasi.

## Menambah endpoint

> Gunakan prism-service-dev. Di feature yang saya buka, tambahkan endpoint
> inquiry berdasarkan kontrak backend terlampir. Gunakan alias yang sudah
> tersedia. Buat draft, validasi di Studio lokal, uji response sukses dan
> gagal dengan mock, lalu terapkan ke config yang saya tunjuk.

## Memperbaiki mapping

> Gunakan prism-service-dev untuk memperbaiki response endpoint /xxx yang
> field referensinya kosong. Baca fungsi jq yang digunakan dan kontraknya.
> Jangan ubah endpoint lain. Validasi scoped jq dan mock dengan fixture
> yang saya berikan; laporkan bagian yang belum teruji.

## Routing atau collection bersyarat

> Gunakan prism-service-dev. Tambahkan routing konvensional/syariah pada
> http_call_pre berdasarkan aturan bisnis terlampir. Uji aturan pertama
> cocok dan fallback. Collection log hanya dijalankan bila kondisi yang
> saya berikan terpenuhi. Jangan menyatakan collection log teruji lewat mock.

## Studio belum dapat diakses

> Gunakan prism-service-dev untuk menyiapkan kandidat dan fixture
> validasi. Studio belum berjalan; sertakan perintah helper yang harus
> dijalankan developer. Jangan mengklaim compile atau Run berhasil.
