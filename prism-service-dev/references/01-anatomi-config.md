---
title: Anatomi config Prism
summary: Struktur file config, kunci x-* yang dibaca engine, dan urutan eksekusi step.
---

# Anatomi config Prism

Satu file config = satu Swagger 2.0 + kunci tambahan berawalan `x-` yang
dibaca engine Prism.

<!-- sumber: prism/config/swagger.go -->
**Hanya lima kunci `x-` yang dibaca engine.** Kunci `x-` lain di file
config **diabaikan diam-diam** — tidak error, tapi juga tidak berpengaruh:

| Kunci | Letak | Isi |
|---|---|---|
| `x-base-middlewares` | root config | middleware global, dijalankan sebelum middleware operation |
| `x-base-pipelines` | root config | step yang berlaku untuk **semua** operation di file ini |
| `x-middlewares` | per operation | step fase middleware (`logging`, `rate_limit`) |
| `x-pipelines` | per operation | step utama operation itu |
| `x-common-response` | per operation | boolean, panjang `responseCode` saat Prism error (lihat di bawah) |

> Pernah ditemukan `x-plugins` di satu operation production. Engine tidak
> membacanya — isinya tidak pernah jalan. Kalau menemukan kunci semacam itu,
> laporkan ke user sebagai temuan, jangan ikut menirunya.

## Kerangka file

```json
{
  "swagger": "2.0",
  "info": { "title": "…", "version": "1.0.0" },
  "host": "backend.internal.example",
  "basePath": "/tabunganemas",
  "x-base-pipelines": [
    { "type": "failure_handler", "jq": "restSwitchingBaseErrorResponseMapper" }
  ],
  "paths": {
    "/inquiry": {
      "post": {
        "summary": "…",
        "operationId": "…",
        "parameters": [ { "in": "body", "name": "body", "required": true, "schema": { … } } ],
        "responses": { "200": { "description": "OK" } },
        "x-middlewares": [ { "type": "logging", "sampleRate": "10" } ],
        "x-pipelines": [ … ]
      }
    }
  }
}
```

Bagian swagger biasa (`info`, `parameters`, `responses`) bukan hiasan:
<!-- sumber: prism/loader/loader_config.go getOperationSchemaValidator -->
parameter `in: body` dengan schema dipakai untuk membentuk validator
operation. Eksekusinya dilakukan oleh plugin **`validate_json_schema`**,
bukan otomatis oleh `validate_request`. Pastikan plugin schema ada pada
pipeline efektif bila validasi bentuk request dibutuhkan.

## Bentuk satu step

Setiap elemen `x-pipelines` adalah objek dengan `type` wajib, ditambah
field khusus plugin itu:

```json
{ "type": "transform_request_body", "jq": "{ norek: .norek }" }
```

<!-- sumber: prism/pipeline/registry.go Create -->
`type` yang tidak terdaftar di engine → compile gagal:
`plugin not registered: <nama>`. Tidak ada fallback, tidak ada step yang
dilewati diam-diam.

## Fase dan urutan eksekusi

Tiap plugin punya fase tetap (bukan ditentukan urutan penulisan):
`middleware`, `pre`, `main`, `post`. Lihat `02-katalog-plugin.md` untuk
fase tiap plugin.

<!-- sumber: prism/loader/loader_config.go mergePlugins -->
Urutan akhir setelah `x-base-pipelines` digabung dengan `x-pipelines`:

```
1. middleware   x-base-middlewares → x-middlewares
2. pre  dari x-base-pipelines  →  pre  dari x-pipelines
3. main dari x-pipelines; kalau operation tidak punya, baru pakai punya base
4. post dari x-pipelines       →  post dari x-base-pipelines   ← base JALAN TERAKHIR
```

Dua konsekuensi yang sering disalahpahami:

- **`post` milik base pipeline berjalan paling akhir**, sesudah semua post
  milik operation. Itulah sebabnya `failure_handler` di `x-base-pipelines`
  cocok sebagai pemeta error terakhir untuk seluruh file.
- **`main` tidak digabung, tapi ditimpa.** Kalau operation punya
  `http_call` sendiri, `http_call` milik base tidak dipakai sama sekali.

<!-- sumber: prism/loader/loader_config.go buildCompiledOperation (checkHttpCallExist) -->
**Ada `http_call` implisit.** Kalau `x-base-pipelines` tidak memuat
`http_call`, engine menyisipkan satu otomatis dengan
`url = host + path`. Jadi operation tanpa `http_call` eksplisit tetap
memanggil backend — ke `host` + path operation itu apa adanya. Kalau
tujuannya bukan itu, tulis `http_call` sendiri.

Di dalam `x-base-pipelines`, teks `path` pada URL diganti mengikuti path
operation yang sedang dibangun — ini alasan URL di base pipeline bisa
berlaku untuk banyak operation sekaligus.

## Alur data antar step

Yang mengalir antar step berubah bentuk sepanjang pipeline:

| Tahap | Isi `.` (input jq) |
|---|---|
| `validate_request` | body request masuk apa adanya |
| `transform_request_body` | body request masuk → keluarannya jadi body yang dikirim ke backend |
| `transform_request_header` | keluarannya jadi map header yang dikirim ke backend |
| `http_call` | mengirim hasil dua step di atas |
| `transform_response_body` | body response dari backend → keluarannya jadi response ke pemanggil |
| `transform_response_status` | **status code** (angka), bukan body |
| `failure_handler` | body response saat jalur gagal |
| `set_custom_context_pre/post` | body request/response saat ini; keluaran digabung ke context, body tetap |
| `collection_log_inquiry/payment` | objek snapshot request/response + custom_context + x_request_id |
| `collection_log_validate` | body request saat ini |

Karena itu urutan `transform_request_body` sebelum `transform_request_header`
bukan selera: header sering dibangun dari hasil body yang sudah
ditransformasi, bukan dari body asli.

## Error yang dibentuk engine sendiri

Saat pipeline gagal karena hal teknis (bukan karena `failure_evaluation`),
engine mengisi response error sendiri. `x-common-response` menentukan
panjang kodenya: `false`/tidak diisi → **2 digit**; `true` → **10 digit**.

| Penyebab | 2 digit | 10 digit | responseDesc |
|---|---|---|---|
| body gagal validasi JSON Schema | `30` | `4000000030` | pesan detail per field |
| `validate_request`/transform gagal dieksekusi | `30` | `4000000030` | Format Data Salah |
| timeout baca response backend | `68` | `5040000068` | Transaction Timeout |
| gagal konek ke backend / response kosong | `96` | `5030000096` | System Maintenance |
| error lain | `X5` | `50000000X5` | Internal Server Error |

Catatan penting: `x-common-response: true` hanya mengubah kode yang
**dibentuk Prism**. Kalau backend membalas kode 2 digit dan tidak ada error
di sisi Prism, kode backend diteruskan apa adanya.

Kode-kode di atas berbeda dari kode yang Anda tulis sendiri di
`validate_request` atau di pemeta error `failure_handler` — yang itu
sepenuhnya milik config.

## Penanda FAILURE: sekali gagal, sisanya dilewati

<!-- sumber: prism/plugins/*.go — pengecekan ctx.Vars[FAILURE] di awal Execute -->
Pipeline punya satu penanda `FAILURE`. Begitu penanda itu menyala,
**hampir semua plugin melewati dirinya sendiri** dan langsung lolos tanpa
mengerjakan apa pun.

Penanda menyala kalau:

- `validate_request` menolak request, atau
- `failure_evaluation` pada `http_call` menyatakan response backend gagal,
  atau backend memang error/timeout.

Yang **tetap berjalan** saat FAILURE menyala hanya:

| Plugin | Guna |
|---|---|
| `failure_handler` | memetakan body error jadi bentuk standar |
| `failure_handler_status` | memetakan status code saat error |
| `collection_log_payment` dengan `"run_on_failure": true` | tetap mencatat transaksi gagal |

Konsekuensi praktis yang sering bikin salah paham:

- `transform_response_body` dan `transform_response_status` **tidak jalan**
  saat request gagal. Jangan menaruh logika penanganan error di situ — itu
  tugas `failure_handler`.
- Response error yang sampai ke pemanggil dibentuk oleh `validate_request`
  (untuk gagal validasi) atau `failure_handler` (untuk gagal backend),
  bukan oleh transform response biasa.
- Kalau user melapor "kalau sukses hasilnya benar, kalau gagal formatnya
  aneh", periksa `failure_handler` dan predefined function pemetanya —
  bukan `transform_response_body`.

## Parsing angka request

<!-- sumber: prism/runtime/router.go HandleRequest; prism-studio/internal/orchestrator/orchestrator.go -->
Sejak 6 November, runtime HTTP Prism memakai decoder `UseNumber()` agar
integer besar tidak langsung dibulatkan ke float64. Studio kini memakai
`UseNumber()` untuk body Run dan snapshot trace. Teks JSON body editor
juga dikirim tanpa re-serialize melalui JavaScript Number; Request Preview
menampilkan `bodyJSON` agar angka tidak membulat saat respons API dibaca
browser. Penyimpanan kasus uji dari panel Run memakai jalur teks yang sama.

Ini bukan jaminan semua operasi jq atau decoding response backend
mempertahankan presisi. Ikuti tipe string bila kontrak menetapkan ID
sebagai string; uji integer besar pada jalur yang memang memakainya.
