---
name: prism-service-dev
description: Develop or fix PRISM middleware service configs, endpoints, pipeline plugins, jq mappings and aliases, then verify drafts with Prism Studio compile, scoped jq checks, dry-run and mock responses. Use for PRISM config development, not changes to the Go engine or Studio application itself.
metadata:
  version: "0.1.0"
  studio-validation-protocol: "1"
---

# Mengembangkan service PRISM dengan AI

Kerjakan config service PRISM (Swagger 2.0 + ekstensi pipeline) pada
checkout feature pengguna. Prism Studio menjadi pemeriksa eksekusi;
skill ini tidak menggantikan engine atau mengasumsikan model berjalan di
Studio. Claude Code, Codex CLI/IDE, dan Kiro CLI menggunakan alur sama.

## Mulai dari konteks yang tersedia

Cari checkout feature, config tujuan, alias ID, predefined functions,
contoh `.http`, kontrak backend dan request/response contoh. Baca endpoint
sejenis sebelum menambah pola. Jika feature atau kontrak belum dapat
ditentukan, tanyakan bagian yang menghalangi pekerjaan; jangan menebak
nama field backend, host, alias, atau kode respons.

Baca [anatomi config](references/01-anatomi-config.md) saat merancang
pipeline; [katalog plugin](references/02-katalog-plugin.md) dan
[kapabilitas baseline](references/plugins.json) saat memilih plugin/scope.
Gunakan [jq dan alias](references/03-jq-alias.md),
[konvensi tim](references/04-konvensi.md), dan
[resep tugas](references/05-resep.md) sesuai pekerjaan. Ikuti pilihan user
jika berbeda dari konvensi tim. [Sumber dan konflik](references/06-sumber-dan-konflik.md)
menjelaskan batas dokumentasi; baseline bukan bukti engine yang di-deploy.

## Batas perubahan

- Ubah hanya endpoint/asset yang diotorisasi, dengan diff sekecil kebutuhan.
  Buat draft lokal dan verifikasi; terapkan ke checkout sesuai otorisasi
  yang sudah diberikan. Jangan meminta persetujuan ulang untuk edit lokal
  yang sudah diminta user. Jangan commit, push, deploy atau Live Run tanpa
  permintaan yang mencakup tindakan itu.
- Pakai alias ID yang benar-benar tersedia pada feature; jangan menyalin
  nilainya, membuka `.env`, atau membaca secret hanya untuk menemukan nama.
  Definisi fungsi jq dan scope harus diperiksa, bukan ditebak.
- Jangan menyatakan plugin tidak valid hanya karena belum ada pada snapshot
  paket. Bandingkan `GET /api/plugins` dan source checkout engine jika
  tersedia. Kompilasi Studio yang menentukan kecocokan draft dengan engine
  lokal; hasil itu belum membuktikan kesesuaian engine production.

## Aturan file `.http`

Satu file `.http` hanya boleh berisi satu request (satu endpoint). Studio
tidak dapat membaca file dengan banyak request. Varian konvensional dan
syariah ditulis sebagai dua file terpisah (mis. `inquiry_konven.http`,
`inquiry_syariah.http`), tanpa pemisah `###`. Detail di
[konvensi tim](references/04-konvensi.md).

## Jalur cepat: endpoint sederhana

Untuk endpoint inquiry/passthrough dengan kontrak jelas, jangan membaca
semua referensi. Cukup: (1) baca satu endpoint tetangga di config yang
sama, (2) tulis draft, (3) jalankan `compile`, satu `mock` sukses dan satu
`mock` gagal dengan fixture dari kontrak. `dry-run` opsional. Rencana
cukup satu kalimat; tulis kandidat langsung bila kontrak sudah lengkap.
Path pada `--path` harus memakai `basePath` config (mis.
`/restswitching/customer/inquiry`); bila hasil `ok:false` tanpa detail,
periksa path ini dulu. Bila hanya satu hal yang belum jelas (mis. path
backend), tanyakan satu pertanyaan itu, jangan daftar panjang.
`--expect-request` cukup `method` dan `body`; URL hasil alias sulit ditebak.
`mock --expect-failure` wajib disertai `--expect-response`. Beri `--url`
sebagai dua argumen terpisah (`--url http://127.0.0.1:8080`), bukan variabel
shell tanpa kutip.

Jika pesan user di luar pekerjaan config PRISM atau tidak jelas, jawab
satu-dua kalimat lalu tanyakan kontrak/endpoint yang dimaksud. Jangan
mulai mengubah file sebelum tujuan dan kontraknya terang.

## Implementasi dan validasi

Rancang urutan step serta kontrak masuk/keluar. Simpan kandidat sebagai
file draft JSON lokal; endpoint lama dan field tak terkait harus tetap
utuh. Bila menyentuh jq, periksa setiap ekspresi pada **plugin dan field**
yang tepat. Scope `execution_criteria.jq`, `body.jq`, `header.jq`, dan
`conditional_evaluation[].jq` tidak sama dengan jq utama.

Gunakan [protokol validasi Studio](references/studio-validation.md).
Jalankan helper terbundel dengan Python 3.9+ dari path skill yang sebenarnya
(ditemukan melalui daftar/path skill assistant; jangan mengasumsikan cwd):

```sh
python3 /path/to/prism-service-dev/scripts/studio_validate.py --url http://127.0.0.1:8080 doctor
```

Helper menerima `jq`, `compile`, `dry-run`, dan `mock`, serta mengeluarkan
ringkasan tanpa payload/secret/trace mentah. Gunakan `--help` pada subcommand
untuk argumen. Helper tidak menyimpan draft ke Studio dan tidak memiliki
perintah Live Run. Jika Studio belum tersedia, siapkan draft dan daftar
pemeriksaan, laporkan validasi belum dilakukan. Jangan mengarang hasil atau
memanggil backend langsung sebagai pengganti Studio.

Verifikasi sesuai dampak:

1. **Jq + compile**: jq scoped pada ekspresi yang berubah, lalu compile
   draft lengkap. HTTP 200 belum berarti lulus; periksa `ok` dan exit code.
2. **Dry-run** dengan request contoh. Studio protokol v1 berhenti sebelum
   langkah jaringan pertama. Step skipped tidak terbukti dieksekusi.
   Preview utama bisa belum tersedia karena hook pre.
3. **Mock** untuk mapping response, failure handler, dan step setelah
   batas jaringan. Periksa kontrak dengan `--expect-request` dan
   `--expect-response` dari fixture yang diturunkan dari kontrak (bukan
   menyalin hasil aktual untuk membuat test lulus). Uji respons sukses dan
   gagal yang relevan. Mode mock memakai satu respons yang sama untuk semua
   hook HTTP; itu tidak membuktikan rangkaian token/lookup yang memerlukan
   respons berbeda. Collection log selalu dilewati pada mock.
4. Bila draft sudah lolos dan edit checkout memang diotorisasi, terapkan
   diff lalu compile/validasi config tersimpan agar yang diserahkan sama
   dengan kandidat yang diuji. Jangan menerapkan draft yang gagal.

Jebakan engine: gunakan `select(...)` untuk routing/kriteria; output
`false` tetap memicu. Context lama menang saat key bertabrakan pada
`set_custom_context_pre/post`. `$request` dapat sudah ditransformasi.
`rate_limit` baseline masih stub. Jangan menjanjikan sifat engine yang
tidak diperiksa pada versi pengguna.

## Hasil yang diserahkan

Sebut config/endpoint yang berubah, pemeriksaan yang benar-benar dijalankan,
assertion kontrak yang lulus/gagal, serta hal yang belum terbukti: trace
collection, backend nyata, perbedaan engine deploy, atau multi-hook mock.
Jika validasi gagal, laporkan tahap dan perbaiki penyebab yang jelas;
setelah dua percobaan dengan penyebab sama tanpa bukti baru, jelaskan
kebutuhan data berikutnya. Detail error berpotensi berisi alias terurai;
gunakan ringkasan helper dan Studio viewer yang meredaksi untuk diagnosis.

Lihat [contoh permintaan](references/example-requests.md) untuk memulai.
