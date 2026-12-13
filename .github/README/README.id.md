# 🌌 Manga Translate Studio

**Ruang kerja desktop untuk menerjemahkan dan meninjau manga, komik, dan webtoon.**

[![Lisensi](https://img.shields.io/badge/Lisensi-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Bahasa Antarmuka](https://img.shields.io/badge/Bahasa%20Antarmuka-10-7b61ff)](../../locales/index.json)
[![Windows](https://img.shields.io/badge/Windows-Tersedia-2ea44f)](#ketersediaan-platform)
[![macOS](https://img.shields.io/badge/macOS-Segera%20Hadir-lightgrey)](#ketersediaan-platform)
[![Linux](https://img.shields.io/badge/Linux-Segera%20Hadir-lightgrey)](#ketersediaan-platform)
[![Proyek Saudara](https://img.shields.io/badge/Proyek_Saudara-Manga_Cleaner_Studio-ff007f)](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner)

---

## 📖 Tentang

Manga Translate Studio membantu Anda menerjemahkan halaman komik, meninjau hasilnya, dan menyiapkan naskah teks untuk digunakan bersama [Manga Cleaner Studio](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner). Aplikasi ini juga dapat menyalin (transkripsi) teks halaman tanpa menerjemahkannya, sehingga Anda dapat memilih alur kerja yang paling sesuai dengan proyek Anda.

Antarmuka tersedia dalam sepuluh bahasa. Anda dapat memilih bahasa antarmuka secara terpisah dari bahasa sumber dan bahasa target yang digunakan untuk terjemahan.

### <a id="ketersediaan-platform"></a>Ketersediaan platform

Aplikasi terpaket saat ini tersedia untuk **Windows**. Paket untuk macOS dan Linux saat ini belum tersedia.

---

## 🖥️ Alur kerja studio

![ANTARMUKA MANGA TRANSLATE STUDIO](../Ui.png)

> **Catatan gambar:** Panel komik dalam tangkapan layar ini disertakan semata-mata untuk mendemonstrasikan antarmuka aplikasi dan alur kerja penerjemahan. Karya seni tetap menjadi hak milik pemegang hak ciptanya masing-masing.

---

## ✨ Fitur

- **Terjemahkan atau transkripsikan:** Bekerja dengan terjemahan halaman atau ekstrak teks yang terlihat tanpa terjemahan.
- **Tinjau halaman demi halaman:** Edit hasil, bandingkan alternatif terjemahan, dan pantau status setiap halaman.
- **Kerjakan secara massal (batch):** Terjemahkan halaman secara berurutan dan tinjau halaman yang sudah selesai sementara sisa batch terus diproses.
- **Pilih pengaturan bacaan Anda:** Pilih jenis komik, bahasa sumber dan target, serta pengaturan pembacaan teks opsional.
- **Sesuaikan panduan terjemahan:** Tambahkan aturan gaya dan terminologi, serta pilih jenis teks dan catatan mana yang harus ditangani oleh AI.
- **Pilih cara AI berpikir:** Aktifkan atau nonaktifkan penalaran tambahan jika tersedia. Model yang dipilih menentukan seberapa banyak penalaran digunakan; beberapa model mewajibkannya.
- **Lihat ringkasan AI:** Baca ringkasan penalaran jika model yang dipilih menyediakannya.
- **Gunakan profil penyedia tersimpan:** Pisahkan akun penyedia dan model pilihan Anda.
- **Tinjau riwayat penggunaan:** Lihat tanggal, penyedia, profil, percobaan permintaan, serta jumlah token jika dilaporkan oleh penyedia.
- **Ekspor hasil kerja Anda:** Buat skrip Manga Cleaner, file teks biasa, atau dokumen Word.
- **Gunakan kanvas dengan nyaman:** Gulir halaman panjang, perbesar dengan Ctrl atau Alt + roda mouse, geser dengan menahan Spasi, dan atur ulang zoom dengan klik tengah.

Hubungkan **Google Gemini**, **Ollama** (lokal atau cloud), atau **OpenRouter**. Model dan fitur yang tersedia bergantung pada akun penyedia dan model yang Anda pilih.

---

## 🤝 Proyek terkait dan kredit

Manga Translate Studio adalah proyek saudara dari [Manga Cleaner Studio](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner), yang berbagi bahasa desain dan konvensi file yang sama.

- **[NeTRuNNeRGLiTCH](https://github.com/NeTRuNNeRGLiTCH):** Pembuat Manga Cleaner Studio dan arsitektur studio dasarnya.
- **[MavikBow](https://github.com/MavikBow):** Pembuat asli sistem antrean batch multi-tugas, stabilisasi tema gelap, dan arsitektur peningkatan UI yang diperkenalkan di Manga Cleaner Studio v3.2.0.
- **[santiagodvergara05-debug](https://github.com/santiagodvergara05-debug):** Kontributor inti di Manga Cleaner Studio dan arsitek utama Manga Translate Studio.

---

## 📜 Lisensi

Didistribusikan di bawah **Lisensi Apache 2.0**. Lihat [LICENSE](../../LICENSE).
