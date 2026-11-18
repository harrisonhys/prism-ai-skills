# Audit perubahan engine PRISM — Oktober–November 2026

Audit: **18 November 2026**. Sumber: riwayat Git dan source checkout lokal
`../prism`, branch `rc/v1.1.0`, HEAD
`7c6f08561991f033fe7d4052e1167f7769d1b397` (16 November 2026).
Cakupan: commit yang terjangkau dari HEAD dengan tanggal 1 Oktober sampai
18 November 2026; bukan bukti deployment production atau perubahan remote
yang belum tersedia di checkout. Tidak ada fetch atau perubahan repo engine.

## Perubahan pada periode ini

| Tanggal | Commit | Perubahan dan dampak config |
|---|---|---|
| 21 Oktober | `fddc0eb` | Fungsi jq `generateUUID` (UUID v4 string) dan `generateTimestampMilis` (Unix milidetik string), keduanya tanpa argumen. `$x_request_id` ditambahkan pada `transform_response_body` dan `failure_handler`. |
| 3 November | `72507b7` | Retry EOF pada `utils.CallApi` memakai `client.CloseIdleConnections()`, tanpa assertion langsung `Transport.(*http.Transport)`. Tetap retry sekali untuk error yang memuat `: EOF`; bukan retry semua error dan bukan bukti idempotensi transaksi. |
| 6 November | `45b1db6` | Parser request JSON pada runtime HTTP memakai `json.Decoder.UseNumber()` untuk menghindari konversi awal integer besar ke float64. Tidak mengubah parser body Run Studio. |
| 9 November | `3e8bf64`, `751123a` | `http_call_pre.conditional_evaluation` memilih URL dan method dari aturan pertama yang cocok; commit kedua menambahkan pengujian. |
| 10 November | `8ab704a` | Plugin `set_custom_context_pre` dan `set_custom_context_post`: jq mengisi context tanpa HTTP dan tanpa mengganti body. |
| 16 November | `ca14f2c` | `execution_criteria: {jq}` opsional pada ketiga `collection_log_*`, dievaluasi sebelum jq utama dan panggilan trace. |

Ada tujuh commit non-merge: enam baris di atas, dengan satu baris memuat
implementasi dan test terpisah. Merge terakhir adalah `7c6f085`.

<!-- sumber: prism/plugins/custom_function/gojq.go; plugins/failure_handler.go; plugins/transform_response_body.go; utils/commons.go; runtime/router.go; plugins/httpcall_pre.go; plugins/set_custom_context_pre.go; plugins/set_custom_context_post.go; plugins/collection_log_*.go -->

## Aturan penggunaan yang perlu diketahui agent

- `conditional_evaluation` dan `execution_criteria` memeriksa output jq,
  bukan truthiness boolean: tidak ada output, null, atau string kosong
  tidak memicu; **false dan 0 tetap memicu**. Gunakan `select(...)`.
- `http_call_pre` mendukung routing baru, tetapi constructor
  `http_call_post` belum menginisialisasi `conditional_evaluation`.
- `set_custom_context_pre/post` menjalankan `merge(hasilBaru, contextLama)`:
  context lama menang saat key bertabrakan. Keduanya skip saat FAILURE.
- Guard FAILURE collection log diperiksa lebih dulu. Payment dengan
  `run_on_failure: true` masih tunduk pada `execution_criteria`.
- Scope `$custom_context` pada `execution_criteria.jq` tidak berlaku pada
  jq utama collection log. Validate menerima body request; inquiry/payment
  menerima objek snapshot termasuk `.custom_context` dan `.x_request_id`.
- `$request` di transform response/failure handler/context adalah body
  request saat step dijalankan, bisa sudah ditransformasi. Simpan data awal
  ke context sebelum transform bila dibutuhkan kemudian.

Tabel lengkap: [katalog agent](02-katalog-plugin.md).
Fungsi jq: [jq dan alias](03-jq-alias.md).

## Informasi lama yang dikoreksi saat audit

Daftar engine kini **18 plugin**, bukan 14. Dua plugin baru November
melengkapi dua plugin September yang sebelumnya belum dicatat:
`http_call_post` (`6528099`) dan `validate_json_schema` (`b11ca6e`).
Keduanya sudah ada sejak 7 September; jangan menyebutnya fitur November.

`validate_request` menjalankan validasi bisnis jq; validasi schema terpisah
pada `validate_json_schema`. `transform_request_body/header` sudah memiliki
variabel tambahan yang belum tercatat di katalog lama. Config juga membaca
`x-base-middlewares`; total kunci ekstensi yang dicatat kini lima.

## Perbedaan dan batas verifikasi Studio

<!-- sumber: prism-studio/internal/orchestrator/orchestrator.go; internal/httpapi/jqvalidate.go; internal/jqvalidate/jqvalidate.go; internal/plugincatalog/behavior_drift_test.go -->

- Studio mengimpor plugin engine melalui `replace gateway => ../prism`;
  katalog baru perlu build/restart Studio agar termuat.
- Body Run dan snapshot Studio kini memakai `UseNumber()`. Frontend
  mengirim teks JSON body asli untuk Run/live-run dan penyimpanan kasus
  uji; `bodyJSON` pada Request Preview menjaga tampilan angka besar.
- `validate-jq` menerima `field` untuk memilih scope jq bersarang melalui
  `plugins.json.jqScopes`. Field tidak dikenal ditolak HTTP 400. Pemanggil
  lama tanpa field tetap memakai jqVars plugin.
- Diagnostik variabel engine sudah mencakup `$response`, `$x_request_id`,
  dan lokasi variabel lain pada scope terbaru.
- Form routing menyediakan kondisi, URL, method opsional, urutan, tambah,
  dan hapus aturan. Form collection log menyediakan kriteria jq opsional.
  `header`, `body`, dan field lanjutan lain tetap memakai JSON tambahan.
- Dry-run kini berhenti sebelum langkah jaringan pertama (termasuk hook
  HTTP dan collection log). Langkah lanjutan dilewati dengan SkipReason;
  preview utama tidak dibuat bila ada hook yang harus berjalan lebih dulu.
  Live Run tetap tersedia lewat pengakuan eksplisit untuk kondisi ini;
  dry-run error tetap memblokir pengiriman.
- Mock melewati `collection_log_*` karena client trace terpisah. Hasil
  mock tidak membuktikan evaluasi kriteria atau pencatatan trace.
- Test drift registrasi memeriksa nama plugin; test perilaku memeriksa
  guard FAILURE dan client trace yang diketahui. Field/fase/scope masih
  memerlukan pemeriksaan source. Pemeriksa FAILURE kini mengikuti delegasi
  `HTTPCallPost.Execute` ke `HTTPCallPre.Execute` dan gagal jika bentuk
  delegasi yang dikenali berubah.

## Verifikasi lokal

Dari root `prism-studio`, jalankan:

```sh
go test ./internal/plugincatalog/ ./internal/jqvalidate/
go test ./...
git diff --check
```

Checkout sibling engine harus tersedia agar drift benar-benar diperiksa.
Tidak ada panggilan backend/trace production dalam audit ini. Perubahan
ini menyelaraskan informasi, manifest Studio, dan pemeriksa drift; juga
mengubah parser Run, pencegatan dry-run, form routing/kriteria, dan validasi
field bersarang. Implementasi plugin engine tetap berasal dari sibling
checkout.

Hasil audit 18 November 2026: **287 test lulus**, `go vet ./...` dan
`git diff --check` lulus. Pada macOS audit ini, suite penuh dijalankan
menggunakan `TMPDIR=/private/tmp go test ./...` karena default temporary
path `/var/...` dinormalisasi resolver menjadi `/private/var/...`, sehingga
assertion path pada test asset gagal jika memakai TMPDIR bawaan. Review Go
atas perubahan pemeriksa drift dan test validasi tidak menemukan masalah.

## Tindak lanjut implementasi Studio

Perbaikan implementasi disertai pengujian regresi. Lihat
[bukti pengujian](engine-sync-testing.md) untuk RED/GREEN, cakupan, dan
batas pengujian browser. Hasil 287 test di atas adalah audit informasi awal;
hasil implementasi terbaru dicatat pada laporan pengujian tersebut.
