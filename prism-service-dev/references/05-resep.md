---
title: Resep tugas
summary: Langkah konkret per jenis permintaan pengguna, plus checklist selesai.
---

# Resep tugas

Tiga jenis permintaan yang paling sering datang. Pakai resepnya sebagai
kerangka, bukan naskah — langkah yang tidak relevan boleh dilewati, tapi
**verifikasi di bagian akhir tidak pernah boleh dilewati.**

---

## Resep 1 — Memperbaiki config yang error

**Ciri permintaan:** "kenapa endpoint X error", "responsnya kosong",
"gagal waktu Run", user menempelkan pesan error atau screenshot trace.

1. **Baca pesan errornya dulu, jangan langsung menebak.** Cocokkan dengan
   tabel ini:

   | Pesan | Artinya |
   |---|---|
   | `plugin not registered: X` | `type` salah ketik atau tipe itu memang tidak ada |
   | error compile menyebut baris jq | ekspresi jq salah sintaks |
   | alias tidak ditemukan | `$id` tidak ada di project itu |
   | step merah di trace | pipeline berhenti di step itu — lihat input/output-nya |
   | response kosong / field hilang | hampir selalu `transform_response_body` |
   | status code tak sesuai | `transform_response_status` |

2. **Persempit ke satu step.** Di trace, buka step merah dan bandingkan
   input dengan output yang diharapkan. Kalau semua step hijau tapi
   hasilnya salah, masalahnya ada di pemetaan — bukan di alur.
3. **Uji hipotesis di jq playground** sebelum mengubah config. Tempel input
   nyata dari trace, jalankan ekspresi yang dicurigai, lihat hasilnya.
4. **Perbaiki sekecil mungkin.** Satu step, satu ekspresi. Jangan menulis
   ulang endpoint karena satu field salah.
5. Verifikasi (lihat checklist di bawah).

---

## Resep 2 — Menambah endpoint baru ke config yang sudah ada

**Ciri permintaan:** "tambahkan endpoint /xxx", "buatkan API untuk …",
biasanya disertai kontrak backend atau contoh cURL.

1. **Kumpulkan empat hal ini dulu.** Kalau ada yang belum jelas, tanya:

   - path + method endpoint baru (sisi pemanggil);
   - kontrak request/response yang dijanjikan ke pemanggil;
   - URL + kontrak backend tujuan, dan alias `url_*` mana yang dipakai;
   - apakah ini inquiry, payment, atau sekadar meneruskan.

2. **Cari endpoint tetangga yang paling mirip di file yang sama** dan
   jadikan pola. Itu sumber paling sahih untuk alias, error mapper,
   pencatatan, dan gaya penulisan jq layanan tersebut.
3. **Rancang daftar step** mengikuti urutan baku di `04-konvensi.md`.
   Sebutkan rencana itu ke user sebelum menulis kalau endpoint-nya tidak
   sepele.
4. **Tulis entri `paths` baru** — hanya itu. Jangan menyentuh operation
   lain. Isi juga `summary`, `operationId`, `parameters` (schema body), dan
   `responses`.
5. **Tulis jq-nya bertahap**, uji satu per satu di jq playground:
   pemetaan request dulu, lalu header, lalu pemetaan response.
6. **Tawarkan file `.http`** untuk endpoint baru itu, di folder yang cocok
   supaya muncul sebagai Contoh Request. Satu file berisi satu request saja;
   varian konven dan syariah dibuat sebagai dua file terpisah
   (aturan di `04-konvensi.md`).
7. Verifikasi.

---

## Resep 3 — Menambah / mengubah step pada endpoint yang ada

**Ciri permintaan:** "tambahkan validasi jam operasional", "tambah header
X", "endpoint ini harus ikut tercatat", "arahkan ke host syariah kalau …".

1. **Tentukan plugin dan fasenya** lewat `02-katalog-plugin.md`. Fase
   menentukan urutan eksekusi, bukan posisi penulisan — tapi tetap tulis di
   posisi yang wajar agar mudah dibaca.
2. **Cek dulu apakah sudah ada yang mengerjakan itu.** Contoh yang sering
   terlewat: `failure_handler` sudah ada di `x-base-pipelines`, validasi
   cut-off sudah dilakukan predefined function di endpoint sebelahnya.
3. **Pemilihan host konvensional vs syariah** bukan step baru — itu
   `conditional_evaluation` di `http_call` atau `http_call_pre` yang sudah
   ada. Uji aturan pertama yang cocok serta fallback.
4. **Menambah field ke response** berarti mengubah `transform_response_body`
   yang ada, bukan menambah step baru.
5. Untuk menyimpan data antar step tanpa HTTP, gunakan
   `set_custom_context_pre/post`; periksa tabrakan key dengan context lama.
6. Untuk collection log bersyarat, gunakan `execution_criteria.jq` dengan
   `select(...)`; uji kondisi menjalankan dan melewati di lingkungan trace
   terkontrol. Mock Studio melewati plugin ini.
7. Verifikasi.

---

## Checklist selesai

Sebuah pekerjaan belum selesai sebelum semua ini benar:

- [ ] Config **berhasil compile** (Simpan di Studio tidak menolak).
- [ ] **Dry-run** dengan payload contoh berjalan sampai step `http_call`.
- [ ] **Request Preview**, dari dry-run atau mock, menunjukkan URL, method, dan header yang benar,
      dengan alias sudah tersubstitusi.
- [ ] Kalau ada `transform_response_body`: keluarannya sudah diuji dengan
      contoh response backend dan cocok dengan kontrak.
- [ ] Endpoint atau field lain **tidak ikut berubah**.
- [ ] Tidak ada nilai secret yang tertulis di config maupun di penjelasan.

## Bentuk laporan ke user

Singkat, dan jujur soal batasnya:

1. **Apa yang diubah** — file, endpoint, step mana.
2. **Hasil verifikasi** — compile, dry-run, isi Request Preview.
3. **Apa yang belum terbukti** — sebut eksplisit. Dry-run tidak pernah
   membuktikan backend menerima request; response backend nyata belum
   pernah dilihat kecuali user menjalankan Live Run.
4. **Yang perlu diputuskan user**, kalau ada: alias yang belum dibuat,
   kode response baru, atau bagian kontrak yang masih ditebak.

Jangan menyimpulkan "sudah jalan" dari dry-run hijau. Yang benar: "compile
dan dry-run hijau; belum diuji ke backend sungguhan".
