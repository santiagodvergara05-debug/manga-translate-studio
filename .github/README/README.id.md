# 🌌 Manga Translate Studio

**Ruang kerja desktop untuk menerjemahkan dan meninjau manga, komik, dan webtoon.**

[![Lisensi](https://img.shields.io/badge/Lisensi-Apache_2.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)
[![Bahasa Antarmuka](https://img.shields.io/badge/Bahasa%20Antarmuka-10-7b61ff)](../../locales/index.json)
[![Windows](https://img.shields.io/badge/Windows-Tersedia-2ea44f)](#ketersediaan-platform)
[![macOS](https://img.shields.io/badge/macOS-Segera%20Hadir-lightgrey)](#ketersediaan-platform)
[![Linux](https://img.shields.io/badge/Linux-Segera%20Hadir-lightgrey)](#ketersediaan-platform)
[![Proyek Saudara](https://img.shields.io/badge/Proyek_Saudara-Manga_Cleaner_Studio-ff007f)](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner)

---

[English](README.md) | [Español](.github/readme/README.es.md) | [Português (Brasil)](.github/readme/README.pt-BR.md) | [简体中文](.github/readme/README.zh-CN.md) | [한국어](.github/readme/README.ko.md) | [Bahasa Indonesia](.github/readme/README.id.md)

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
- **Gunakan profil penyedia tersimpan:** Simpan akun penyedia, kredensial, model, dan pengaturan yang didukung secara terpisah.
- **Tinjau penggunaan dan harga:** Lihat penggunaan token yang tersedia dan estimasi biaya lokal berdasarkan tarif penyedia yang dapat dikonfigurasi.
- **Ekspor hasil kerja Anda:** Buat skrip Manga Cleaner, file teks biasa, atau dokumen Word.
- **Gunakan kanvas dengan nyaman:** Gulir halaman panjang, perbesar dengan Ctrl atau Alt + roda mouse, geser dengan menahan Spasi, dan atur ulang zoom dengan klik tengah.

Penyedia AI yang didukung saat ini adalah Google Gemini dan Ollama. Ketersediaan penyedia dan kemampuan model bergantung pada konfigurasi masing-masing penyedia.

---

## 🤝 Proyek terkait dan kredit

Manga Translate Studio adalah proyek saudara dari [Manga Cleaner Studio](https://github.com/NeTRuNNeRGLiTCH/manga-cleaner), yang berbagi bahasa desain dan konvensi file yang sama.

- **[NeTRuNNeRGLiTCH](https://github.com/NeTRuNNeRGLiTCH):** Pembuat Manga Cleaner Studio dan arsitektur studio dasarnya.
- **[MavikBow](https://github.com/MavikBow):** Pembuat asli sistem antrean batch multi-tugas, stabilisasi tema gelap, dan arsitektur peningkatan UI yang diperkenalkan di Manga Cleaner Studio v3.2.0.
- **[santiagodvergara05-debug](https://github.com/santiagodvergara05-debug):** Kontributor inti di Manga Cleaner Studio dan arsitek utama Manga Translate Studio.

---

## 🧑‍💻 Pengembang dan kontributor

Penyiapan kode sumber, peta direktori proyek, petunjuk pemaketan, panduan kontribusi penyedia, dan pemeriksaan pull-request tersedia di [CONTRIBUTING.md](../../CONTRIBUTING.md). Untuk kontribusi bahasa antarmuka, lihat [TRANSLATION.md](../../TRANSLATION.md).

## 📜 Lisensi

Didistribusikan di bawah **Lisensi Apache 2.0**. Lihat [LICENSE](../../LICENSE).