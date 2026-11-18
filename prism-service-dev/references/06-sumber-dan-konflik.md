---
title: Sumber dan konflik
summary: Dari mana isi folder ini berasal, dan titik-titik di mana dokumen resmi berbeda dari perilaku engine.
---

# Sumber dan konflik

## Urutan sumber kebenaran

Kalau dua sumber berbeda, yang di atas menang:

1. **Source code engine** (`prism/plugins/*.go`, `prism/loader/`,
   `prism/config/swagger.go`) — ini yang benar-benar dijalankan.
2. **Perilaku nyata di Prism Studio** — compile + dry-run memakai plugin engine yang sama, tetapi inisialisasi
   body, mode mock, dan pencegatan HTTP Studio bisa berbeda (lihat catatan
   perubahan engine).
3. **Config production** di checkout — pola yang sudah lolos review, tapi
   bisa memuat sisa lama yang tidak lagi berlaku.
4. **Dokumen resmi** (Confluence: *Developer Guide* dan *User Guide — Api
   Integration using Prism*) — akurat untuk gambaran besar, tapi ada
   beberapa detail yang tertinggal dari engine.

Ini bukan alasan mengabaikan dokumen resmi: dokumen itulah yang memuat
maksud dan konvensi. Tapi untuk pertanyaan "apa yang sebenarnya terjadi
saat jalan", source yang memutuskan.

## Konflik yang sudah diperiksa

Semua baris di bawah sudah diadu langsung ke source engine. Yang tertulis
di folder ini mengikuti kolom "Yang berlaku".

| Topik | Kata dokumen resmi | Yang berlaku (source) |
|---|---|---|
| Variabel di `transform_response_body` | User Guide mencontohkan `.request` / `.response_native` bisa dipakai | Input `.` tetap body response, sehingga `.request` / `.response_native` bukan field konteks otomatis. Variabel `$request`, `$custom_context`, `$header`, `$x_request_id` tersedia pada checkout terkini |
| Status HTTP saat `validate_request` menolak | Developer Guide: HTTP 400 | **200.** Ketiga cabang gagal menyetel `http.StatusOK` (`validate_request.go`) — badan response-nya yang membawa `responseCode` |
| Fase `collection_log_validate` | User Guide: post | **pre** (`collection_log_validate.go: Phase()`), sesuai Developer Guide |
| `rate_limit` | User Guide: "membatasi jumlah request" | **Stub.** `Execute` mengembalikan nil tanpa membatasi apa pun (`ratelimit.go`) |
| `run_on_failure` | tidak disebut di dua dokumen | Ada, tapi **hanya dibaca `collection_log_payment`** |
| `getFromRequestHeader` di `transform_request_body` | User Guide menyiratkan bisa | Bisa pada checkout terkini: `transform_request_body` menyediakan `$header` |

## Temuan di config production

Ditemukan saat memeriksa checkout, bukan di dokumen mana pun:

| Temuan | Di mana | Akibat |
|---|---|---|
| `x-plugins` (berisi `rate_limit`) | `prism-core-collection`, `/tabunganemas/order/payment` | engine hanya membaca `x-middlewares` — step itu tidak pernah jalan |
| `validate_json_schema` sebagai `type` | checkout yang sama | **Valid** pada checkout terkini; terdaftar sejak commit `b11ca6e` (7 September 2026), terpisah dari `validate_request` |
| `drop_query_params` | `prism-common`, `http_call` config oauth | tidak ada di source engine mana pun |
| `run_on_failure` pada `transform_response_body` | config yang sama | diabaikan; field ini milik `collection_log_payment` |
| Alias berawalan `secret_` | `prism-common` | ~~tidak ikut disamarkan Prism Studio~~ — **sudah diperbaiki**: `redact.SecretAliasPrefixes` kini memuat `auth_` dan `secret_` |

Temuan `validate_json_schema` sudah dikoreksi berdasarkan source terkini;
jangan menghapus plugin itu sebagai tipe invalid. Temuan `secret_` adalah
riwayat bug yang sudah ditutup. Tiga temuan lain tetap perlu dilaporkan
bila dijumpai, tanpa merapikan config di luar tugas.

## Cara memperbarui folder ini saat engine naik versi

Yang perlu diperiksa ulang, berurut dari yang paling sering berubah:

1. **Daftar plugin** — tidak perlu di-grep manual lagi: jalankan
   `PRISM_ENGINE_DIR=<checkout prism> go test ./internal/plugincatalog/`.
   Test itu yang membandingkan `pipeline.Register(...)` di source engine
   dengan `plugins.json`, dan **gagal** kalau ada yang bertambah atau
   hilang. Kalau checkout engine tidak ada, test-nya skip — jadi hasil
   "ok" tanpa checkout bukan bukti apa-apa. Setelah `plugins.json`
   diperbarui, samakan tabel di `02-katalog-plugin.md`.
2. **Fase tiap plugin** — `grep -rn 'func (.*) Phase()' prism/plugins/`.
3. **Field tiap plugin** — `grep -o 'cfg\["[a-z_]*"\]' prism/plugins/<file>.go`.
4. **Variabel jq** — `grep -rn 'WithVariables' prism/plugins/`.
5. **Fungsi bawaan** — `grep -o 'WithFunction("[a-zA-Z0-9_]*"' prism/plugins/custom_function/gojq.go`.
6. **Kunci `x-`** — `prism/config/swagger.go` (lima yang dibaca).
7. **Urutan merge base pipeline** — `mergePlugins` di `prism/loader/loader_config.go`.

Ketujuh perintah itu juga yang dipakai saat folder ini disusun, jadi
hasilnya bisa dibandingkan langsung baris per baris.

> Sasaran jangka panjangnya bukan memperbarui file ini manual tiap rilis,
> melainkan **Capability Manifest** yang di-generate dari engine (lihat
> `claude/f3-build-with-ai-design.md` §13). Selama manifest itu belum ada,
> daftar di sini adalah salinan manual — dan itulah alasan halaman ini ada.

## Audit Oktober–November 2026

Acuan commit `7c6f085` pada branch `rc/v1.1.0`, audit 18 November 2026.
Lihat [rincian perubahan dan keterbatasan Studio](engine-changes.md).
Test drift daftar plugin membandingkan nama registrasi; itu **belum**
membuktikan kecocokan field, fase, atau scope variabel. Periksa ketiganya
langsung terhadap source dan compile engine.
