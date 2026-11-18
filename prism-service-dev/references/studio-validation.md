# Menggunakan Prism Studio sebagai alat validasi

## Persiapan lokal

Prism Studio harus berjalan pada mesin yang dapat diakses assistant CLI
pada loopback. Tentukan URL, nama feature dari `/api/features`, dan config
atau draft lokal. Jangan mengasumsikan nama folder feature sama dengan
label Studio. Default helper: `http://127.0.0.1:8080`.

Jika source Studio tersedia, jalankan dengan checkout feature pengguna dan
mode viewer untuk validasi tanpa menampilkan secret:

```sh
go run ./cmd/prism-studio-server -addr 127.0.0.1:8080 -root /path/to/feature -mode viewer
```

Perintah dijalankan dari root checkout Studio. Butuh toolchain yang sesuai
`go.mod` serta checkout engine sibling `../prism`. Binary siap pakai juga
bisa digunakan; skill ini tidak otomatis menginstal atau menyalakan server.
Jangan mengganti mode/server milik user yang sedang digunakan tanpa konteks.

`doctor` memeriksa `GET /api/env.validationCapabilities`:
`protocolVersion="1"`, `dryRunStopsBeforeNetwork=true`, `jqFieldScopes=true`,
`draftConfig=true`, `mock=true`. Helper menolak server tanpa jaminan ini
**sebelum POST apa pun**. Ini mendeteksi protokol Studio, bukan versi engine
production. Restart/upgrade Studio jika capabilitas belum tersedia.

Helper hanya mengakses HTTP loopback; tidak mengikuti redirect atau proxy
lingkungan. Jangan mengubah URL menjadi host publik untuk menyiasati
keterbatasan akses. Session cloud yang tidak menjangkau mesin pengguna perlu
meminta pengguna menjalankan helper dan mengirim ringkasan, bukan mengaku
sudah menjalankan pemeriksaan.

Jalankan pemeriksaan secara berurutan pada satu instance Studio; jangan
memparalelkan compile/jq/Run antarfeature karena tabel alias dan predefined
function engine bersifat global proses. Jangan menangkap log server mentah
ke laporan/chat: log engine dapat memuat alias terurai walaupun report helper
sudah diringkas.

## Contoh menjalankan helper

Ganti `/path/to/skill` dengan path skill terpasang dan `feature-yang-ada`
dengan nama feature dari `doctor`. File di bawah adalah input lokal yang
harus disiapkan dari kontrak; bukan file yang otomatis tersedia di paket.

```sh
python3 /path/to/skill/scripts/studio_validate.py doctor
python3 /path/to/skill/scripts/studio_validate.py jq --feature feature-yang-ada --plugin collection_log_validate --field execution_criteria.jq --expression condition.jq
python3 /path/to/skill/scripts/studio_validate.py compile --feature feature-yang-ada --draft candidate.json
python3 /path/to/skill/scripts/studio_validate.py dry-run --feature feature-yang-ada --draft candidate.json --method POST --path /service/inquiry --body request.json
python3 /path/to/skill/scripts/studio_validate.py mock --feature feature-yang-ada --draft candidate.json --method POST --path /service/inquiry --body request.json --response backend-success.json --expect-request expected-request.json --expect-response expected-response.json
```

`--url` dan `--timeout` diletakkan sebelum subcommand. `--draft` dan
`--config` saling eksklusif. `--headers` dan `--query` menerima file objek
JSON dengan nilai string. Body/draft/mock dikirim menggunakan token JSON
asli agar integer besar dan decimal tidak dibulatkan oleh Python.

File `--expect-request` memuat satu atau lebih key `method`, `url`, `body`.
Nilainya harus sama persis dengan preview; header sengaja tidak dimasukkan
agar fixture tidak berisi nilai Authorization. `--expect-response` adalah
body response akhir yang diharapkan, dibandingkan persis. Untuk pengujian
jalur gagal gunakan `mock ... --expect-failure --expect-response expected-error.json`.
Tanpa fixture expected, `ok` hanya membuktikan proses, bukan kebenaran mapping.

Helper tidak mencetak input/output, URL backend, cURL, header, pesan error
engine, atau nilai alias. Report menunjukkan status, langkah, ketersediaan
preview dan hasil assertion. Exit 0 berarti pemeriksaan yang diminta
lulus; exit nonzero berarti gagal/terblokir. Untuk detail, buka Studio
viewer yang meredaksi. Mode editor dapat menampilkan secret; jangan menyalin
trace mentahnya ke chat atau menyimpannya dalam laporan.

## API yang digunakan

| Tujuan | Method dan path | Syarat hasil |
|---|---|---|
| Deteksi kapabilitas | GET `/api/env` | protokol validasi v1 |
| Feature dan plugin | GET `/api/features`, `/api/plugins` | feature/plugin nyata tersedia |
| Jq scoped | POST `/api/feature/{feature}/validate-jq` | `ok=true`; kirim `plugin`, `field`, `jq`, `usePredefinedFunctions=true` |
| Compile kandidat | POST `/api/validate` | `feature` dan `draftConfig` atau `config`; `ok=true` |
| Dry-run | POST `/api/run` | `mode=dry_run`, status sesuai; lihat skipped |
| Mock | POST `/api/run` dengan `mock` | `mode=mock`, assertion kontrak sesuai |

Helper tidak memiliki rute PUT/DELETE/save/live-run. Bahkan ketika
`liveRunAllowed=true`, helper tidak menggunakannya. Kebutuhan Live Run atau
pencatatan collection diuji terpisah sesuai otorisasi user dan environment.
