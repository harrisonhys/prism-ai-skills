---
title: Katalog plugin
summary: 18 tipe plugin yang terdaftar di engine — fase, field, variabel jq, dan kapan dipakai.
---

# Katalog plugin

<!-- sumber: prism/plugins/*.go — pipeline.Register(...) + Phase() -->
Daftar ini adalah **baseline** yang diperiksa terhadap checkout engine
pada audit November 2026. Tipe yang tidak terdaftar di engine pengguna
membuat config gagal compile. Jika plugin belum tercantum di snapshot ini,
periksa registry/source engine dan `GET /api/plugins` sebelum menyimpulkan
bahwa plugin itu invalid. Versi production tetap perlu dikonfirmasi.

> **Salinan yang dibaca mesin ada di `internal/plugincatalog/plugins.json`.**
> File itu yang dipakai Studio (form Config, `GET /api/plugins`, dan
> pemeriksa `validate-jq`), dan ada test yang membandingkan isinya dengan
> `pipeline.Register(...)` di source engine — jadi plugin yang hilang atau
> bertambah di engine akan menggagalkan `make test`, bukan diam-diam lolos.
>
> Dokumen ini dan file JSON itu harus bergerak bersama. Kalau berbeda,
> **yang benar adalah `plugins.json`** (itu yang diuji terhadap engine);
> dokumen ini yang perlu diperbaiki. Pemisahannya disengaja: JSON untuk
> mesin, dokumen ini untuk model — di sini ada "kapan dipakai", urutan,
> dan jebakan yang tidak muat di skema.

| Tipe | Fase | Field | Ringkas |
|---|---|---|---|
| `logging` | middleware | `sampleRate` | catat request/response |
| `rate_limit` | middleware | `rps` | batasi request per detik |
| `validate_request` | pre | `jq` | tolak request yang tidak memenuhi syarat |
| `validate_json_schema` | pre | — | validasi schema body operation |
| `set_custom_context_pre` | pre | `jq` | isi context tanpa mengubah body |
| `collection_log_validate` | pre | `jq`, `execution_criteria` | validasi + pencatatan awal transaksi collection |
| `transform_request_body` | pre | `jq` | susun body untuk backend |
| `transform_request_header` | pre | `jq` | susun header untuk backend |
| `http_call_pre` | pre | `url`, `method`, `conditional_evaluation`, `header`, `body`, `failure_evaluation`, `set_custom_context` | panggil service lain sebelum panggilan utama |
| `http_call` | main | `url`, `method`, `conditional_evaluation`, `failure_evaluation` | panggilan utama ke backend |
| `set_custom_context_post` | post | `jq` | isi context dari response |
| `http_call_post` | post | `url`, `method`, `header`, `body`, `failure_evaluation`, `set_custom_context` | panggil post hook |
| `transform_response_body` | post | `jq` | susun response untuk pemanggil |
| `transform_response_status` | post | `jq` | ubah HTTP status code |
| `failure_handler` | post | `jq` | petakan response error |
| `failure_handler_status` | post | `jq` | petakan status code saat error |
| `collection_log_inquiry` | post | `jq`, `execution_criteria` | catat transaksi inquiry |
| `collection_log_payment` | post | `jq`, `run_on_failure`, `execution_criteria` | catat transaksi payment |

> `custom_function` **bukan** tipe plugin — itu nama package fungsi jq
> bawaan di engine. Jangan pernah menulisnya sebagai `type`.

## Perilaku saat pipeline sudah gagal, dan di mode mock

<!-- sumber: prism/plugins/*.go — pola guard di awal Execute(), + import gateway/client/trace -->
Dua fakta ini menentukan step mana yang jalan setelah `pipeline.FAILURE`
jadi `true`, dan step mana yang **tidak bisa** diuji lewat mode mock
Studio (lihat "Mode mock" di `ARCHITECTURE.md`). Keduanya hidup sebagai
field manifest di `plugincatalog.Plugin` dan diuji terhadap source engine
lewat `behavior_drift_test.go` — kalau berubah di sini, ubah juga
`plugins.json`.

| Tipe | Saat FAILURE sudah `true` (`OnFailure`) | Bisa di-mock? |
|---|---|---|
| `failure_handler` | **run** — justru hanya jalan kalau FAILURE `true` (guard terbalik) | ya |
| `failure_handler_status` | **run** — sama seperti di atas | ya |
| `collection_log_payment` | **depends** — bergantung pada field config `run_on_failure` milik step itu sendiri | **tidak** (`CallsExternalService`) |
| `collection_log_inquiry` | skip (default) | **tidak** (`CallsExternalService`) |
| `collection_log_validate` | skip (default) | **tidak** (`CallsExternalService`) |
| `logging`, `rate_limit` | run | ya |
| plugin lain | skip (default) | ya |

Plugin `collection_log_*` memakai HTTP client sendiri di
`gateway/client/trace` (tidak diekspor), di luar jangkauan seam mock
Studio. Di mode mock, Studio **melewati** step-step ini dan mencatat
alasannya — jangan mengira "skipped" di trace mock berarti step itu sudah
terbukti benar.

**Jangan menganggap default plugin baru itu `skip`+tidak-CallsExternalService
tanpa memeriksa source-nya** — itu memang default paling aman yang dipakai
Studio kalau manifestnya belum diperbarui, tapi kalau plugin baru itu
sebenarnya `run`/`depends` atau memanggil layanan sendiri, default ini
akan menyembunyikan perilaku yang salah, bukan menangkapnya.

## Variabel jq per plugin

<!-- sumber: prism/plugins/*.go — gojq.WithVariables(...) -->
Variabel `$…` di bawah ini hanya tersedia di plugin yang disebutkan. Memakai
`$query` di `transform_response_body`, misalnya, akan gagal compile.

| Plugin | Input `.` | Variabel tambahan |
|---|---|---|
| `validate_request` | body request saat ini | `$header`, `$requestraw` |
| `transform_request_body` | body request saat ini | `$query`, `$custom_context`, `$requestraw`, `$header`, `$x_request_id` |
| `transform_request_header` | **objek kosong `{}`** | `$custom_context`, `$header`, `$request` |
| `http_call` (templating `url`) | body request hasil transform | `$query`, `$custom_context`, `$requestraw` |
| `set_custom_context_pre` | body request saat ini | `$request`, `$response`, `$query`, `$custom_context`, `$requestraw`, `$header`, `$x_request_id` |
| `set_custom_context_post` | body response saat ini | sama seperti varian pre |
| `transform_response_body` | body response saat ini | `$custom_context`, `$header`, `$request`, `$x_request_id` |
| `transform_response_status` | status code (angka) | tidak ada |
| `failure_handler` | body response saat gagal | `$request`, `$custom_context`, `$x_request_id` |
| `collection_log_validate` (`jq` utama) | body request saat ini | tidak ada |
| `collection_log_inquiry/payment` (`jq` utama) | objek snapshot | tidak ada |

<!-- sumber: prism/plugins/httpcall_pre.go, httpcall_post.go, collection_log_inquiry.go -->
Scope untuk field jq bersarang berbeda dari jq utama:

| Field | Input `.` | Variabel tambahan |
|---|---|---|
| `http_call_pre/post.header.jq` | `{}` | `$custom_context`, `$header`, `$request` |
| `http_call_pre.body.jq` | body request saat ini | `$query`, `$custom_context`, `$requestraw`, `$header` |
| `http_call_post.body.jq` | body request saat ini | sama seperti pre, ditambah `$response` |
| `http_call_pre/post.set_custom_context.jq` | response hook | tidak ada |
| `http_call_pre/post.failure_evaluation.jq` | response hook | tidak ada |
| `http_call_pre.conditional_evaluation[].jq` | body request saat ini | tidak ada |
| `collection_log_*.execution_criteria.jq` | sama seperti jq utama plugin | `$custom_context` |

`$request` mengacu ke `ctx.RequestBody` **saat step berjalan**, yang bisa
sudah ditransformasi; `$response` adalah response saat ini. `$header`
adalah header request masuk, `$query` query request, `$x_request_id` ID
request dari konteks. Simpan data asli yang dibutuhkan kemudian lewat
`set_custom_context_pre` sebelum transform request.

Objek snapshot inquiry/payment memuat `.request`, `.response`,
`.request_native`, `.response_native`, `.custom_context`, `.x_request_id`.
`collection_log_validate` menerima body request biasa, bukan objek snapshot.
Jangan memakai `.request`/`.response_native` sebagai field konteks otomatis
di `transform_response_body`; gunakan variabel yang tersedia atau context.

`plugins.json.jqVars` menggambarkan jq utama (atau templating URL untuk
`http_call`), bukan gabungan scope field bersarang. `validate-jq` menerima `field` untuk memilih scope, misalnya
`execution_criteria.jq`, `header.jq`, `body.jq`, atau
`conditional_evaluation[].jq`. Field tak dikenal ditolak; tanpa `field`,
perilaku lama memakai `jqVars`. Compile engine tetap wajib.

## Catatan per plugin

### `validate_request` (pre)

<!-- sumber: prism/plugins/validate_request.go Execute -->
Menolak request sebelum apa pun dikirim ke backend. Aturannya terbalik dari
dugaan kebanyakan orang:

- jq menghasilkan **`null`** → request **lolos**, pipeline lanjut.
- jq menghasilkan **nilai apa pun selain null/string kosong** → nilai itu
  **menjadi response ke pemanggil** (HTTP 200), penanda FAILURE menyala,
  dan sisa pipeline dilewati.

Jadi ekspresinya bukan "cek benar/salah", melainkan "kembalikan body error
kalau ada masalah, kembalikan null kalau aman". Itu sebabnya
`validateCutOffTime` mengembalikan objek `{responseCode, responseDesc}`
saat di luar jam layanan, dan `null` saat masih dalam jam layanan.

Validasi schema kini terpisah di `validate_json_schema` (pre), yang
menggunakan validator dari `parameters` operation. `validate_request`
hanya menjalankan jq validasi bisnis. Letakkan validasi schema sebelum
validasi bisnis bila diperlukan. <!-- sumber: prism/plugins/validate_json_schema.go -->

```json
{ "type": "validate_request",
  "jq": "validateCutOffTime(\"$param_time_transaction_open\"; \"$param_time_transaction_close\")" }
```

### `transform_request_body` (pre)

Keluarannya menjadi body yang dikirim ke backend. Ini tempat pemetaan nama
field pemanggil → nama field backend.

```json
{ "type": "transform_request_body",
  "jq": "{ norek: .norek, nilaiTransaksi: (.amount | tonumber), reffIdSwitching: generateReffSwitching }" }
```

### `transform_request_header` (pre)

Keluarannya menjadi map header. Nilai `Authorization` diisi **nama alias**,
bukan token:

```json
{ "type": "transform_request_header",
  "jq": "{ \"Accept-Version\": \"1.0\", \"Authorization\": \"$auth_core_collection_service\" }" }
```

### `http_call` (main)

```json
{ "type": "http_call",
  "url": "$url_core_collection_konven/v1/top-up/inquiry",
  "conditional_evaluation": [
    { "jq": "select(.norek[0:1] == \"6\")", "url": "$url_core_collection_syariah/v1/top-up/inquiry" }
  ],
  "failure_evaluation": { "jq": "select(.responseCode != \"00\")", "timeout": 10000 } }
```

- `url` — selalu `$alias` + path, **tidak pernah host literal**. Selain
  alias biasa, URL mengenal `$x_native_host`: diganti nilai header
  `X-Native-Host` dari request masuk.
- `method` — opsional; kalau kosong mengikuti method operation.
- `conditional_evaluation` — daftar aturan pengalihan URL. `jq`-nya sebuah
  `select(...)`: kalau menghasilkan nilai (cocok), `url` di entri itu yang
  dipakai. Pola paling umum: pilih host konvensional vs syariah dari
  digit pertama nomor rekening.
- `failure_evaluation` — `jq` berupa `select(...)` yang menandai response
  backend sebagai gagal walau HTTP-nya 200 (mis. `responseCode != "00"`),
  plus `timeout` dalam milidetik. `timeout` yang kosong/0 jatuh ke timeout
  global engine (`REST_TIMEOUT`, default 45000 ms).

### `http_call_pre` (pre)

Panggilan ke service lain **sebelum** panggilan utama — mis. ambil token.
Hasilnya disimpan lewat `set_custom_context` (objek berisi `jq`), lalu
bisa dibaca step berikutnya sebagai `$custom_context`.

<!-- sumber: prism/plugins/httpcall_pre.go, httpcall.go initHttpCallConditionalEvaluation -->
`http_call_pre` mendukung `conditional_evaluation: [{jq, url, method}]`.
Aturan pertama dengan output selain null/string kosong dipilih; gunakan
`select(...)`, karena output boolean `false` tetap dianggap cocok. Jika
tidak cocok, URL/method default dipakai; method pada aturan opsional.
URL terpilih mendukung templating jq. Uji cabang cocok, fallback, dan
prioritas saat beberapa aturan cocok.

`http_call_post` menggunakan helper pre untuk header/body/context, tetapi
constructor-nya **belum memuat `conditional_evaluation`** pada checkout ini.
Jangan menganggap fitur routing pre otomatis berlaku di post.

### `set_custom_context_pre` / `set_custom_context_post`

<!-- sumber: prism/plugins/set_custom_context_pre.go, set_custom_context_post.go, httpcall_pre.go merge -->
Keduanya menerima `jq` wajib dan mengisi `$custom_context` tanpa panggilan
HTTP serta tanpa mengubah body request/response. Pre memakai body request
sebagai `.`, post memakai body response. Tempatkan sebelum step yang
membaca context itu. Keduanya skip saat FAILURE menyala.

Hasil jq digabung rekursif dengan context lama menggunakan
`merge(hasilBaru, contextLama)`: **nilai lama menang** jika key sama.
Pilih key berbeda atau sertakan perubahan langsung pada ekspresi pemakai;
jangan menjanjikan bahwa menulis key sama akan menimpa nilai lama.
Hasil tanpa output tidak mengubah context.

### `transform_response_status` (post)

Input `.` adalah **status code sebagai angka**, bukan body:

```json
{ "type": "transform_response_status", "jq": "if . == 201 then 200 else . end" }
```

### `failure_handler` / `failure_handler_status` (post)

Dipakai saat jalur gagal (termasuk gagal karena `failure_evaluation`).
Biasanya memanggil predefined function pemeta error, dan ditaruh di
`x-base-pipelines` supaya berlaku untuk semua operation di file itu.

### `collection_log_inquiry` / `collection_log_payment` / `collection_log_validate`

Pencatatan transaksi collection ke trace service. Input `.`-nya objek
snapshot untuk inquiry/payment (lihat tabel scope di atas). Validate
menerima body request saat ini. `collection_log_payment`
juga menerima `run_on_failure` (boolean) supaya tetap mencatat saat
transaksi gagal.

`collection_log_validate` berfase **pre** (memvalidasi ke trace service
sebelum payment diproses; gagal = FAILURE menyala dan response trace
service langsung dikembalikan), dua lainnya berfase **post**.

<!-- sumber: prism/plugins/collection_log_inquiry.go initExcecutionCriteria; collection_log_payment.go; collection_log_validate.go -->
Ketiganya mendukung `"execution_criteria": {"jq": "select(...)"}` opsional,
diperiksa setelah guard FAILURE dan sebelum jq utama/panggilan trace.
Tidak ada output, null, atau string kosong berarti skip tanpa panggilan
trace; **false, 0, objek, dan array tetap menjalankan**. Error jq diteruskan
sebagai error step. Tanpa field ini perilaku lama tetap berlaku.
`run_on_failure: true` pada payment hanya melewati guard FAILURE; kriteria
masih dapat melewati pencatatan. Mock Studio tetap melewati semua collection
log sehingga tidak membuktikan evaluasi kriteria ini.

Ketiganya memanggil trace service lewat alias sistem yang **wajib ada** di
project itu — kalau belum ada, minta user membuatnya dulu:

| Alias | Dipakai oleh |
|---|---|
| `url_switching_trace` | `collection_log_inquiry`, `collection_log_payment` |
| `url_switching_trace_validation` | `collection_log_validate` |
| `auth_switching_trace` | ketiganya |

### `logging` dan `rate_limit` (middleware)

```json
{ "type": "logging", "sampleRate": "10" }
{ "type": "rate_limit", "rps": 100 }
```

Perhatikan tipenya berbeda dan **tidak boleh tertukar**: `sampleRate`
adalah **string**, `rps` adalah **angka**. <!-- sumber: prism/plugins/ratelimit.go — cfg["rps"].(float64) tanpa pengecekan -->
Engine membaca `rps` lewat type assertion tanpa penjaga, jadi menulis
`"rps": "100"` (string) membuat engine **panik saat memuat config**, bukan
sekadar error yang rapi.

> <!-- sumber: prism/plugins/ratelimit.go — Execute() mengembalikan nil -->
> **`rate_limit` belum berfungsi.** Plugin-nya terdaftar dan `rps` dibaca,
> tapi `Execute` tidak membatasi apa pun — ini stub. Boleh ditulis demi
> konsistensi dengan endpoint sejenis, tapi **jangan pernah menyatakan ke
> user bahwa endpoint sudah terlindungi rate limit** karenanya. Pembatasan
> nyata ada di API Gateway, di depan Prism.

## Field yang tampak valid tapi diabaikan engine

<!-- diverifikasi: tidak ada di source engine yang ter-pin di checkout ini -->
Ditemukan di config production, tapi **tidak dibaca engine** — ditulis pun
tidak berpengaruh:

| Ditemukan | Di mana | Status |
|---|---|---|
| `drop_query_params` | field `http_call` | tidak ada di source engine |
| `run_on_failure` | pada `transform_response_body` | hanya dibaca `collection_log_payment` |
| `x-plugins` | level operation | engine hanya membaca `x-middlewares` |

Jangan meniru ketiganya. Kalau menemukannya di config yang sedang
dikerjakan, sebutkan ke user sebagai temuan — bisa jadi config itu
menyasar engine versi lain, dan itu keputusan user, bukan Anda.

## Form Studio dan dry-run

Studio menyediakan form untuk `conditional_evaluation` pada `http_call`
dan `http_call_pre`: kondisi jq, URL, method opsional, tambah/hapus, serta
pindah prioritas aturan. Ketiga collection log menyediakan tombol Aktifkan
untuk `execution_criteria` beserta editor jq. Hapus field mengembalikan
perilaku tanpa kriteria. Field lanjutan lain tetap bisa diisi lewat JSON.

Dry-run berhenti **sebelum langkah jaringan pertama**, termasuk hook HTTP
dan collection log. Semua langkah setelahnya dilewati; Request Preview
utama tidak dibentuk bila bergantung pada hook yang belum berjalan.
Pakai mock untuk menguji rangkaian hook; collection log tetap dilewati
pada mock dan memerlukan layanan trace terkontrol untuk pengujian nyata.
