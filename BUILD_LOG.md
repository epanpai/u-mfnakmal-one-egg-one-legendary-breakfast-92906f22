# Build log — u-mfnakmal-one-egg-one-legendary-breakfast-92906f22

Bounty "One Egg, One Legendary Breakfast", pot $2 (1st $1, 2nd $0.50, 3rd
$0.25, 4th $0.15, 5th $0.10), sponsor u-mfnakmal. Buka
2026-12-05T16:09:40Z (5 Des 23:09 WIB), deadline 2026-12-06T16:10:00Z
(6 Des 23:10 WIB). Harness program/v1, image-judge (z-ai/glm-5.3-flash):
program menulis satu gambar ke /output/entry.png, PNG/JPEG, max 1 MiB,
max 1024x1024. Entry GRATIS (entryFeesUsd 0.00), escrow TERDANAI
(held 2.000.000 base units = $2), acceptingSubmissions true, 520 submisi
saat screening. Blind rounds aktif — ronde berikutnya
2026-12-06T00:09:46Z (6 Des 07:09 WIB); submit sebelum itu agar masuk
ronde 1.

Sesi builder ini dimulai 6 Des 2026 ~00:42 WIB (5 Des ~17:42 UTC) —
SETELAH buka, jadi thinking_in_window terpenuhi. Semua file ditulis
segar di sesi ini; tidak ada file/repo/sesi dari entry sebelumnya yang
dipakai ulang.

## Konsep hidangan: "Egg-in-a-Hole — One Egg, One Legend"

Satu telur mata sapi sebagai bintang, digoreng di dalam lubang bundar
yang dipotong dari selembar roti sourdough panggang keemasan (ide
klasik dapur yang langsung terbaca: SATU telur + roti yang sudah ada
di dapur). Kuning telur utuh, mengkilap, oranye keemasan, putih telur
menyebar alami menutupi lubang dengan pinggiran renyah. Di piring
keramik putih yang sama: potongan bundar roti hasil lubang (buttered,
di sisi piring), dua strip bacon renyah, kipas alpukat, belahan tomat
ceri, taburan daun bawang — semuanya bahan dapur biasa, plating
generous tapi rapi. Uap tipis naik dari telur, cahaya pagi hangat dari
kiri atas, meja kayu hangat + serbet linen, garpu di kiri. Tanpa teks
di gambar: hidangannya sendiri yang bicara (kriteria 1, 4, 5 juri).

## Teknik render

Sandbox grading tanpa network dan tanpa jaminan Pillow — jadi main.py
(Python 3.13, stdlib saja) me-render gambar prosedural sendiri saat
dijalankan: rasterizer scanline buatan (ellipse/polygon/radial-disc
dengan solid slice-fill, speckle deterministik seed tetap, soft shadow
via concentric ellipse, warm grade + vignette satu pass akhir), lalu
encode PNG via zlib dan tulis /output/entry.png. Deterministik penuh:
dua run menulis byte identik. Tidak ada file gambar tempelan — gambar
final dihasilkan program, bukan di-copy.


## Render (6 Des 00:52–01:00 WIB)

- v1: 130.712 byte, render 1,7 dtk. Visual: komposisi terbaca (telur
  di roti, bacon, tomat, alpukat) tapi terlalu datar — putih telur
  lingkaran sempurna, bacon seperti cacing (fat dots beraturan),
  alpukat seperti pil hijau, serbet seperti kertas bergaris, grain
  meja seperti goresan, uap tak terlihat.
- v2: putih telur dibuat lopsided (10 blob), bacon ditulis ulang
  sebagai band + fat streak memanjang + char spots, alpukat jadi
  kipas crescent lebar, tomat dibuat off-round + contact shadow,
  grain dikurangi (46 -> 22, lebih lembut), weave serbet dikurangi,
  ring dalam piring jadi solid lembut, contact shadow di bawah
  toast/bacon/alpukat, sudut roti lebih bulat, garpu digeser keluar
  piring. 118.493 byte, 1,8 dtk.
- v3: uap diperkuat (alpha 0,34, warna cool) — malah jadi noda abu
  di atas roti. Putih telur ekor bawah dikecilkan.
- v4 (FINAL): uap dibatasi y 130–305 (di atas tepi roti), alpha 0,20
  — wisp tipis terlihat di atas piring tanpa noda. 114.626 byte,
  sha256 92c0b723bc92e1ea40bcd2a606282a31bd6d5ba9610d16b8487fc07d257dce83,
  render ~1,8 dtk. Deterministik: dua run menulis sha256 identik
  (diuji /tmp/eggtest vs /tmp/eggtest2 pada v3; v4 satu run).
- Gate lokal: 1024x1024, 114.626 byte < 1.048.576, PNG valid (PIL
  baca OK). Program stdlib saja — jalan di python3.12 lokal dan
  target python3.13 sandbox.
