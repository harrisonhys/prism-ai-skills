# Bukti pengujian sinkronisasi engine — 18 November 2026

## Sumber dan tujuan

Tujuan diturunkan dari permintaan pengguna untuk menerapkan seluruh tindak
lanjut audit engine Oktober–November: parsing angka request, pembatasan
jaringan dry-run, scope jq per field, diagnostik variabel, dan form routing
serta execution criteria. Tidak ada file rencana eksternal.

Skenario pengguna: menguji config tanpa mengirim HTTP; mengirim integer
besar tanpa pembulatan; menulis jq pada scope field yang tepat; mengedit
aturan/kriteria tanpa kehilangan field lain; menyimpan input Run yang sama
sebagai kasus uji; mengonfirmasi Live Run saat main preview bergantung hook.

## RED dan GREEN

RED checkpoint pada branch `feature/development/prism-studio`:

- `9c22289`: test runtime/API menunjukkan hook tetap mengirim HTTP,
  integer `9007199254740993` membulat, scope bersarang diabaikan, dan
  variabel engine baru dianggap alias tidak ditemukan.
- `8657ec3`: spesifikasi helper editor/serializer ditambahkan sebelum
  implementasi; eksekusi gagal karena modul helper belum tersedia.
- `9706afe`: compile-time RED karena `RequestPreview.BodyJSON` belum ada,
  dibutuhkan oleh test preview presisi dan redaksi.
- `16573ee`: helper konfirmasi Live Run belum tersedia; test runtime gagal
  dengan `canConfirmLiveRun is not a function`.

GREEN checkpoint: `5a52a38` — `fix: align Prism Studio with October-November engine capabilities`.
Seluruh skenario tersebut lulus setelah implementasi. Perubahan
assertion status response lama memakai `json.Number("202")` sesuai bentuk
snapshot baru, tanpa mengubah angka HTTP pada wire.

## Jaminan yang diuji

| Jaminan | Test | Hasil |
|---|---|---|
| Dry-run tidak mengirim HTTP melalui hook atau collection log; semua langkah sesudah batas jaringan dilewati | `internal/orchestrator/engine_sync_test.go` | PASS |
| Body context, snapshot, preview teks, dan cURL mempertahankan integer besar | test orchestrator + smoke HTTP lokal | PASS |
| Scope jq utama terpisah dari scope field bersarang; field invalid ditolak | `internal/httpapi/engine_sync_test.go` | PASS |
| `$response` dan `$x_request_id` pada scope salah dilaporkan sebagai variabel engine | test API engine sync | PASS |
| Body preview teks dibangun ulang setelah redaksi | `internal/redact/redact_test.go` | PASS |
| Edit kriteria mempertahankan key lain; edit/pindah routing tidak memutasi input | `frontend/tests/engine-sync.test.mjs` | PASS |
| Serializer Run dan kasus uji mempertahankan digit JSON asli | test frontend engine sync | PASS |
| Konfirmasi Live Run menerima batas hook hanya setelah pengakuan; error diblokir | test frontend engine sync | PASS |

## Perintah yang dijalankan

Dari root repo:

```sh
TMPDIR=/private/tmp go test ./...
go vet ./...
git diff 9c22289^ HEAD --check -- . ":!internal/webui/dist"
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

Suite Go lulus seluruh package (306 test/subtest pada run JSON).
Kelima test frontend lulus. TypeScript dan build Vite lulus; output build
berada di `internal/webui/dist`. Vite tetap memberikan peringatan ukuran
chunk serta penggunaan `__dirname` pada konfigurasi, tanpa menggagalkan build.

Smoke HTTP lokal menjalankan backend terhadap salinan `testdata` di
`/private/tmp`, bukan checkout feature production. Diperiksa: penghentian
hook tanpa main preview, scope `execution_criteria.jq`, serta digit besar
pada `requestPreview.bodyJSON` dan cURL. Tidak ada Live Run dikirim.

## Coverage dan batas bukti

Perintah coverage package terkait:

```sh
go test -cover ./internal/orchestrator ./internal/httpapi ./internal/jqvalidate ./internal/plugincatalog ./internal/redact
```

| Package | Statement coverage |
|---|---|
| orchestrator | 90.5% |
| httpapi | 74.9% |
| jqvalidate | 90.2% |
| plugincatalog | 69.0% |
| redact | 89.6% |

Target 80% belum tercapai untuk keseluruhan package httpapi/plugincatalog;
perubahan ini tidak menambahkan test semata untuk menaikkan angka pada
cabang lama di luar tugas. Coverage fungsi baru `allowedVarsForField`
90.9%; `allEngineVars` 100%; `executeSteps` 94.8%; `deepCopyJSON` 81.8%.

Test frontend menguji helper dan serializer; belum mencakup interaksi DOM
Monaco/drag/reorder secara end-to-end. Upaya membuka browser pengujian
menghasilkan **"The browser access host is unavailable"**. Tidak ada klaim
pengujian visual/browser berhasil. Review React memeriksa reset editor pada
pindah/hapus aturan; review Go/TypeScript memeriksa presisi, redaksi, dan
konfirmasi Live Run. Review lintas stack terakhir tidak menemukan isu material.

`TMPDIR=/private/tmp` pada suite Go menghindari assertion path macOS lama
antara `/var/...` dan hasil canonical resolver `/private/var/...`.
Scope jq bersarang yang masih diisi melalui JSON tambahan dapat diperiksa
lewat API `field`; seluruh config tetap perlu compile engine.

Pemeriksaan whitespace source mengecualikan bundel Vite yang dihasilkan:
sebagian template literal vendor Monaco memuat spasi di akhir baris.
Bundel tetap berasal dari build, tidak diubah manual untuk menghapus isi
string vendor tersebut.
