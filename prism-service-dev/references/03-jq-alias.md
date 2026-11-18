---
title: jq, fungsi, dan alias
summary: Aturan menulis jq di config Prism, fungsi bawaan engine, predefined function checkout, dan konvensi alias.
---

# jq, fungsi, dan alias

Hampir semua isi config adalah ekspresi jq. Mesin jq-nya **gojq**, dan
Prism Studio memakai mesin yang sama untuk preview — jadi hasil di jq
playground / mapping editor sama dengan yang terjadi saat request berjalan.

## Aturan menulis jq di config

1. **Satu ekspresi, satu string.** Isi `"jq"` adalah string JSON, jadi
   tanda kutip di dalamnya harus di-escape (`\"`). Ekspresi boleh
   multi-baris (`\n`).
2. **Bangun objek secara eksplisit.** Pola rumahnya menyebut setiap field
   keluaran satu per satu (`{ a: .a, b: .b }`), bukan menyalin objek utuh.
   Ini membuat kontrak keluaran terbaca dari config.
3. **Jangan berasumsi field selalu ada.** Field yang mungkin kosong ditulis
   dengan penjaga: `(.x // null)`, `(if .x == null then null else … end)`,
   atau `(if has("x") then {x: .x} else {} end)` untuk field opsional.
4. **Hati-hati tipe.** Backend sering membedakan angka dan string.
   `.amount | tonumber` untuk ke angka, `sprintf("%.0f"; .nilai)` untuk ke
   string tanpa desimal, `sprintf("%.4f"; .gram)` untuk empat desimal.
5. **Uji sebelum diserahkan.** Setiap ekspresi baru diuji di jq playground
   atau lewat dry-run. Jangan menyerahkan jq yang belum pernah dijalankan.

Idiom yang sudah jadi kebiasaan di config Pegadaian:

```jq
(.discount // "0")                                  # null → nilai default
(.data?.reffCore // "")                             # akses nested yang mungkin tidak ada
(try (.amount | tonumber) catch 0)                  # konversi yang boleh gagal
{base: "x"} + (if has("opt") then {opt: .opt} else {} end)   # field opsional
sprintf("%.0f"; .nilaiTransaksi)                    # angka uang → string tanpa desimal
```

## Fungsi bawaan engine

<!-- sumber: prism/plugins/custom_function/gojq.go — gojq.WithFunction(...) -->
Selalu tersedia di semua ekspresi jq, tanpa perlu file apa pun:

| Fungsi | Guna |
|---|---|
| `generateUUID` | UUID v4 string; tanpa argumen |
| `generateTimestampMilis` | Unix timestamp milidetik sebagai **string**; tanpa argumen, ejaan `Milis` satu l |
| `generateReffSwitching` | nomor referensi unik; tanpa argumen. Format: unixMillis + urutan 4 digit + acak 3 digit |
| `hmacSha256(payload; secret)` | HMAC-SHA256 hex; `payload` boleh objek (otomatis di-JSON-kan) |
| `leftZeroPad(value; length)` | imbuh nol di depan, mis. `"42" → "000042"` |
| `leftSpacePad(value; length)` | imbuh spasi di depan |
| `sprintf(format; arg…)` | format gaya printf: `sprintf("%.4f"; .gram)`, `sprintf("%05d"; 42)` |
| `byteToString(value)` | ubah byte array jadi string, biasanya untuk `$requestraw` |
| `getFromQueryParam($query; key)` | ambil query param pada scope yang menyediakan `$query` |
| `getFromRequestHeader($header; key)` | ambil header pada scope yang menyediakan `$header` |

Dua yang terakhir bergantung pada variabel konteks, jadi hanya bisa dipakai
di step yang punya variabel itu — lihat tabel variabel di
`02-katalog-plugin.md`.

`generateReffSwitching`, `generateUUID`, dan `generateTimestampMilis`
**tidak deterministik**. Timestamp dapat sama jika dipanggil pada milidetik
yang sama. Jangan membandingkan nilai persisnya sebagai patokan output uji.

## Predefined function per project

Selain fungsi bawaan, tiap checkout punya file `predefined_function/*.jq`
berisi fungsi buatan tim. Engine hanya memuat fungsi yang benar-benar
dipakai ekspresi tersebut.

Konvensinya: **nama file `snake_case.jq`, nama fungsi di dalamnya
`camelCase`** — jadi nama file bukan nama yang dipanggil. Contoh nyata:

| File | Fungsi yang didefinisikan |
|---|---|
| `common_cut_off_time_validation.jq` | `validateCutOffTime(open; close)` |
| `restswitching_base_error_response_mapper.jq` | `restSwitchingBaseErrorResponseMapper` |
| `restswitching_collection_error_response_mapper.jq` | `restSwitchingCollectionErrorResponseMapper`, `getReffSwitching(request)` |

**Selalu periksa isi file `.jq` sebelum memanggil fungsinya** — nama fungsi
dan jumlah argumennya tidak bisa ditebak dari nama file. Fungsi milik satu
checkout tidak otomatis ada di checkout lain.

Kalau butuh logika yang sama di lebih dari satu endpoint, usulkan
predefined function baru daripada menyalin ekspresi panjang berkali-kali —
tapi buat file barunya hanya kalau user setuju.

## Alias

Alias adalah nilai yang dipisahkan dari config: host backend, token, dan
parameter yang berbeda antar environment. Dipakai dengan menulis `$id`-nya
di dalam string.

```json
"url": "$url_core_collection_konven/v1/top-up/inquiry"
"jq":  "{ \"Authorization\": \"$auth_core_collection_service\" }"
```

### Konvensi penamaan

<!-- sumber: daftar alias di checkout prism-common / prism-core-* -->

| Prefix | Isi | Contoh |
|---|---|---|
| `url_` | base URL backend tujuan | `url_core_collection_konven`, `url_core_collection_syariah` |
| `auth_` | **secret** — nilai header Authorization | `auth_core_collection_service` |
| `param_` | parameter non-rahasia | `param_time_transaction_open` |
| `realm_` | identitas realm/client | `realm_common_ciam_keycloak_restswitching` |
| `secret_` | rahasia non-Authorization (mis. secret webhook) | `secret_webhook_jira_ariana` |

Pasangan konvensional/syariah (`…_konven` / `…_syariah`) lazim untuk backend
yang terpisah per jenis produk — biasanya dipilih lewat
`conditional_evaluation` pada `http_call`.

### Aturan file alias

- **Satu alias, satu file**, dan **`id` harus sama dengan nama file**
  (tanpa `.json`) — `alias/url_core_new_service.json` berisi
  `{"id": "url_core_new_service", …}`. (Sebagian file lama di checkout
  melanggar ini; jangan tiru, tapi juga jangan diam-diam merapikannya.)
- **`id` ganda = engine gagal start** (fatal), bukan peringatan. Sebelum
  mengusulkan alias baru, pastikan namanya belum dipakai di project itu.
- **Kapan alias dipakai:** di `url` dan di string dalam ekspresi jq. Di
  ekspresi jq, alias diganti **saat kompilasi** — nilainya menjadi literal
  di dalam jq. Itu sebabnya `{"Authorization": "$auth_x"}` bekerja walau
  terlihat seperti string biasa.

### Alias hidup di luar image

Ini memengaruhi apa yang bisa Anda janjikan ke user:

| Folder | Cara deploy | Ubah tanpa build ulang? |
|---|---|---|
| `config/`, `predefined_function/` | ikut di-build ke image | tidak — perlu build & deploy |
| `alias/` | di-mount dari ConfigMap per environment | ya |

Artinya **menambah alias baru bukan pekerjaan yang selesai di repo saja** —
nilainya harus diisi di tiap environment. Saat mengusulkan alias baru,
sebutkan itu ke user, jangan diperlakukan seperti perubahan file biasa.

### Aturan alias untuk Anda

1. **Jangan pernah mengarang id alias.** Pakai hanya yang ada di project
   tersebut. Kalau butuh yang belum ada, minta user membuatnya.
2. **Jangan menulis nilai alias** ke mana pun — config, penjelasan, atau
   contoh. Anda cukup memakai namanya.
3. **Alias milik satu project tidak berlaku di project lain**, meski
   namanya sama. Selalu pakai daftar alias project yang sedang dikerjakan.
4. **Perhatikan yang berawalan `secret_`.** Studio sekarang menyamarkan
   `auth_*` **dan** `secret_*` dari RunTrace (sebelumnya `secret_*`
   terlewat). Tetap perlakukan keduanya sebagai rahasia penuh dan jangan
   pernah menampilkan nilainya kembali — redaksi itu jaring pengaman, bukan
   izin untuk menyebut nilainya.

## Studio memeriksa jq sebelum dijalankan

`POST /api/feature/{feature}/validate-jq` memeriksa ekspresi dalam tiga
tahap — **parse**, lalu **variabel**, lalu **eval** dengan input null —
dan mengembalikan `problems[]` berisi nama yang bermasalah, alasannya, dan
`suggestions` (alias dengan ejaan terdekat). Mapping editor di Studio
memanggilnya sambil user mengetik, jadi dua kesalahan yang dulu baru
ketahuan saat Run sekarang muncul langsung:

- **Variabel yang benar tapi salah tempat.** `$request` di
  `http_call` ditolak karena `$request` tidak tersedia pada templating URL. Daftar variabel sah per plugin diambil dari
  `jqVars` di `internal/plugincatalog/plugins.json`, sumber yang sama dengan
  tabel variabel di `02-katalog-plugin.md`.
- **Alias yang tidak ada.** `$auth_cor` dijawab dengan usulan `$auth_core`.

Dua konsekuensi untuk Anda:

1. Ekspresi yang Anda usulkan **bisa diperiksa tanpa menjalankan request**.
   Pakai itu sebelum menawarkan hasil ke user; jangan menunggu dry-run untuk
   kesalahan yang sudah terdeteksi di sini.
2. Pemeriksa ini **sengaja longgar** saat plugin tidak disebutkan — tanpa
   konteks plugin, semua variabel engine dianggap sah supaya tidak ada
   ekspresi benar yang ditolak. Lolos di sana bukan bukti variabelnya
   tersedia di plugin yang Anda tuju; tabel di `02-katalog-plugin.md` tetap
   yang menentukan.
