---
title: Konvensi Pegadaian
summary: Pola rumah — urutan step baku, bentuk response, penamaan, dan kebiasaan yang diharapkan reviewer.
---

# Konvensi Pegadaian

<!-- File ini milik tim config. Isinya kebiasaan tim, bukan aturan engine. -->
Isi file ini adalah **pola rumah**, bukan batasan teknis. Engine tetap
menerima susunan lain. Tapi config yang menyimpang dari pola ini akan
terasa asing saat direview, jadi ikuti pola ini kecuali ada alasan — dan
kalau menyimpang, sebutkan alasannya ke user.

## Satu repo = satu domain

Endpoint baru masuk ke repo asset yang sesuai domainnya, bukan ke repo yang
kebetulan sedang dibuka:

| Repo | Isi |
|---|---|
| `prism-common` | service bersama lintas domain (location, billing, signature) |
| `prism-core-collection` | produk collection (tabungan emas, gadai, mikro) |
| `prism-core` | core Pegadaian (core-customer, core-tabungan, core-mikro) |
| `prism-digital` | service digital / channel digital |
| `prism-template` | cetakan untuk repo asset baru |

Kalau permintaan user tidak jelas masuk domain mana, tanyakan — memindahkan
endpoint antar repo setelah jadi jauh lebih mahal daripada bertanya di awal.

## Urutan step baku

Pola yang dipakai hampir semua endpoint production:

```
x-middlewares:  logging                 (selalu)
                rate_limit              (endpoint payment / bertrafik tinggi)

x-pipelines:  0. validate_json_schema   (bila validasi schema diperlukan)
              1. validate_request        atau collection_log_validate
              2. transform_request_body
              3. transform_request_header
              4. http_call
              5. transform_response_body
              6. transform_response_status
              7. failure_handler         (biasanya dari x-base-pipelines)
              8. collection_log_inquiry  atau collection_log_payment
```

Plugin `set_custom_context_pre` dapat ditempatkan sebelum transform untuk
menyimpan data request yang dibutuhkan di fase post. Context post harus
diisi sebelum transform response pemakainya; keduanya mengikuti urutan fase
pada `01-anatomi-config.md`.

Aturan pilih-milih:

- **Endpoint inquiry** → langkah 1 `validate_request`, langkah 8
  `collection_log_inquiry`.
- **Endpoint payment** → langkah 1 `collection_log_validate` (sekaligus
  mencatat), langkah 8 `collection_log_payment`, dan tambahkan `rate_limit`
  di middleware.
- **Endpoint yang cuma meneruskan** (tanpa pencatatan transaksi) boleh
  seringkas `transform_request_body` + `http_call`.
- `failure_handler` **jangan ditulis ulang per operation** kalau file itu
  sudah punya `x-base-pipelines` — base pipeline sudah berlaku untuk semua
  operation dan jalannya paling akhir.

## Bentuk response ke pemanggil

Response dibungkus amplop yang sama di seluruh layanan switching:

```json
{ "responseCode": "00", "responseDesc": "Success", "data": { … } }
```

- `responseCode` selalu **string dua digit**, bukan angka.
- `"00"` = berhasil. Kode lain menandakan gagal, dan biasanya diterjemahkan
  oleh predefined function pemeta error, bukan ditulis inline.
- Kode yang sudah dipakai dan artinya sudah disepakati — jangan
  mendefinisikan ulang:

| Kode | Arti | Dari mana |
|---|---|---|
| `00` | sukses | backend |
| `12` | referensi transaksi bermasalah (sudah dipakai / tidak ditemukan) | pemeta error di config |
| `30` | format data salah / gagal validasi schema | dibentuk engine |
| `68` | timeout ke backend | dibentuk engine |
| `90` | di luar jam layanan (cut-off) | `validateCutOffTime` di config |
| `96` | gagal konek ke backend | dibentuk engine |
| `X5` | error internal lain | dibentuk engine |

Kode yang "dibentuk engine" tidak perlu (dan tidak bisa) Anda tulis di
config — cukup diketahui supaya tidak dipakai ulang untuk arti lain. Kalau
operation memakai `x-common-response: true`, kode bentukan engine itu
tampil sebagai 10 digit (`4000000030`, `5040000068`, `5030000096`,
`50000000X5`); kode dari backend tetap diteruskan apa adanya.

- `data` berisi payload sebenarnya. Field angka yang mewakili uang atau
  gram dikirim sebagai **string terformat**, bukan angka mentah:
  `sprintf("%.0f"; .nilaiTransaksi)` untuk rupiah,
  `sprintf("%.4f"; .gram)` untuk gram.
- Field opsional ditambahkan bersyarat, bukan dikirim sebagai `null`:
  `+ (if has("namaRencana") then {namaRencana: .namaRencana} else {} end)`.

## Penamaan

| Hal | Pola | Contoh |
|---|---|---|
| File config | `api_<layanan>[_swagger].json` | `api_restswitching_tabunganemas_swagger.json` |
| Folder contoh request | `http/<slug config tanpa `api_` dan `_swagger`>/` | `http/restswitching_tabunganemas/` |
| File predefined function | `snake_case.jq` | `common_cut_off_time_validation.jq` |
| Fungsi di dalamnya | `camelCase` | `validateCutOffTime` |
| Alias | lihat `03-jq-alias.md` | `url_core_collection_konven` |

Penamaan folder `http/` bukan sekadar rapi: Studio memakai kecocokan nama
itu untuk memunculkan panel **Contoh Request** pada config tersebut. Endpoint
baru sebaiknya dibarengi file `.http` di folder yang cocok, supaya endpoint
itu bisa dijalankan ulang oleh siapa pun tanpa mengetik payload manual.

## File `.http` (HTTP client): satu endpoint per file

Prism Studio membaca file `.http` sebagai satu request per file. File yang
berisi lebih dari satu request (dipisah `###`) tidak terbaca dengan benar
oleh Studio, sehingga Contoh Request tidak muncul atau salah.

- **Satu file `.http` = satu request = satu endpoint.** Jangan menaruh dua
  request atau lebih dalam satu file, juga tidak untuk varian yang
  berpasangan.
- **Varian konvensional dan syariah dipisah menjadi dua file**, masing-masing
  satu request. Contoh: `inquiry_konven.http` dan `inquiry_syariah.http`.
- Nama file: `<operasi>[_<varian>].http` dalam `snake_case`, diletakkan di
  folder `http/<slug config>/` (lihat tabel Penamaan).
- Jangan memakai pemisah `###` di dalam file. Komentar penjelas cukup di
  baris `#` sebelum request.
- Bila endpoint baru butuh beberapa contoh (sukses, gagal, konven, syariah),
  buat satu file per contoh, bukan menggabungkannya.

## Kebiasaan yang diharapkan reviewer

- **Satu endpoint = satu perubahan.** Jangan merapikan format seluruh file
  sambil menambah satu endpoint — diff-nya jadi tidak bisa direview.
- **Ikuti gaya penulisan jq file itu.** Kalau file itu menulis pemetaan
  dalam satu baris panjang, jangan tiba-tiba memecahnya jadi multi-baris
  hanya di endpoint baru.
- **`parameters` diisi sungguhan.** Schema body bukan formalitas — engine
  memakainya sebagai validator request masuk.
- **Endpoint baru meniru tetangganya.** Config sejenis di file yang sama
  adalah contoh paling sahih untuk pola alias, error mapper, dan pencatatan
  yang dipakai layanan itu.

<!-- Tambahkan di bawah ini konvensi baru yang disepakati tim. -->
