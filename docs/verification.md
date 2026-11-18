# Verifikasi repository mandiri

Tanggal: 18 November 2026.

Repository `prism-ai-skills` dipisahkan dari source paket
`prism-studio/skills` pada commit Studio `4729d23`. Kode engine dan aplikasi
Studio tidak disertakan; tidak ada riwayat Git Studio yang diimpor.

## RED → GREEN

- RED `91e0faf`: test `test_release_build_needs_no_studio_checkout` gagal
  dengan `expected six canonical agent references plus catalog and engine audit`.
  Builder lama mencari sumber pada parent repository.
- RED `2a0e184`: import referensi dapat menulis lewat symlink sebelum pemeriksaan;
  reproduksi membuktikan file target di luar repository berubah.
- GREEN: builder melakukan preflight seluruh tujuan sebelum menulis dan memakai referensi lokal dari repository ini. Import dari
  Studio hanya terjadi ketika maintainer memberikan `--sync-from-studio`.
  Test menyalin source ke folder sementara tanpa checkout Studio dan
  berhasil menghasilkan kedua ZIP.

## Hasil aktual

```sh
python3 -m unittest discover -s tests -v
python3 build.py --check
python3 build.py
git diff --check
```

**14 test lulus**, pemeriksaan file/link lulus, kedua ZIP berhasil dibuat.
Test meliputi instalasi tiga target pada home sementara, larangan menimpa,
ringkasan helper tanpa payload/secret, scope jq, penolakan server lama dan
redirect, presisi integer/decimal, assertion boolean/angka, dan build mandiri.

`dist/` dan cache Python diabaikan Git. Builder memakai allowlist file;
tidak membawa `.env`, `.git`, config production atau source aplikasi Studio.

## Batas verifikasi

Test assistant dan mock backend berasal dari paket awal; pada pemisahan
repository ini yang diuji ulang adalah test otomatis installer/builder/helper.
Tidak ada klaim pengujian aktivasi native baru pada Claude Code, Codex, atau
Kiro. Penggunaan helper tetap memerlukan aplikasi Studio terpisah yang
menyediakan `validationCapabilities.protocolVersion=1`.

Pemeriksaan build tidak membandingkan referensi lokal dengan checkout
Studio lain secara implisit. Saat baseline engine berubah, maintainer perlu
mengimpor/review referensi secara eksplisit dan menguji ulang kontraknya.
