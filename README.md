# Pantau Dekarbonisasi Kelistrikan — ASEAN & Global

Aplikasi visualisasi interaktif berbasis Streamlit untuk Final Project mata kuliah **Visualisasi Data Lanjut (CAK7AGB4)**, Program Studi Magister Informatika, Telkom University.

## Pengguna Sasaran
**Analis Perencanaan Transisi Energi, Direktorat Jenderal EBTKE (Kementerian ESDM)** yang mengevaluasi posisi dekarbonisasi kelistrikan Indonesia terhadap kawasan ASEAN dan global menjelang rapat evaluasi bauran EBT dan forum energi regional.

## Sumber Data
- **Portal:** Our World in Data — Energy Dataset (berbasis Ember & Energy Institute)
- **Tautan sumber:** https://ourworldindata.org/datasets/energy/owid-energy
- **Cakupan olahan (`data/owid_energy_clean.csv`):** 5.594 baris (negara dengan kode ISO 3 huruf, tahun 2000–2025) dan 22 variabel inti sektor kelistrikan.

## Fitur Utama & Keputusan Desain
- **4 Panel Terpadu:** P1 (dot plot peringkat & jarak dari median), P2 (tren vs median kawasan lain & deteksi kenaikan 2 tahun berturut-turut), P3 (audit ambang tahunan & rincian bauran listrik), serta P4 (pencar hubungan global dengan korelasi Pearson & Spearman).
- **Interaksi Terkoordinasi:** Mengklik titik negara mana pun pada P1 otomatis memperbarui fokus negara di P2, P3, dan P4 sekaligus.
- **Normalisasi Indikator:** Setiap indikator jumlah (MtCO₂eq, TWh) dilengkapi bentuk ternormalisasinya (gCO₂eq/kWh, %, kWh/kapita) sebagai nilai bawaan.
- **Penanganan Data Hilang:** Sel kosong tidak pernah diganti nol; garis tren terputus pada tahun hilang dan negara tanpa data dicatat eksplisit.

## Cara Menjalankan Lokal
```bash
pip install -r requirements.txt
python prepare_data.py
streamlit run app.py