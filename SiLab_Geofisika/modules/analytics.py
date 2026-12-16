import numpy as np
from scipy import stats
import matplotlib.pyplot as plt

class Analytics:
    """Mengolah statistik peminjaman dan menyiapkan visualisasi laboratorium."""

    def __init__(self, database):
        self.database = database

    def lab_usage_summary(self):
        records = self.database.get_bookings()
        names = ["Lab Geolistrik", "Lab Seismik", "Lab Komputasi", "Lab Petrofisika"]
        counts = np.array([sum(r["lab"] == name and r["status"] in ["Disetujui", "Menunggu"] for r in records)
                           for name in names], dtype=int)
        return [{"lab": name, "jumlah": int(count)} for name, count in zip(names, counts)]

    def duration_statistics(self):
        records = self.database.get_bookings(statuses=["Disetujui", "Menunggu"])
        durations = np.array([
            (int(r["end_time"][:2]) * 60 + int(r["end_time"][3:])) -
            (int(r["start_time"][:2]) * 60 + int(r["start_time"][3:]))
            for r in records
        ], dtype=float)
        if durations.size == 0:
            return {}
        result = {
            "rata_rata_durasi_menit": round(float(np.mean(durations)), 2),
            "median_durasi_menit": round(float(np.median(durations)), 2),
            "standar_deviasi_menit": round(float(np.std(durations)), 2),
        }
        if durations.size >= 3 and np.std(durations) > 0:
            result["uji_normalitas_shapiro_p_value"] = round(float(stats.shapiro(durations).pvalue), 4)
        else:
            result["uji_normalitas_shapiro_p_value"] = None
        return result

    def plot_lab_usage(self):
        summary = self.lab_usage_summary()
        labels = [x["lab"].replace("Lab ", "") for x in summary]
        values = np.array([x["jumlah"] for x in summary])
        fig, ax = plt.subplots(figsize=(9, 4))
        bars = ax.bar(labels, values)
        ax.set_title("Jumlah Pengajuan per Laboratorium")
        ax.set_ylabel("Jumlah pengajuan")
        ax.set_xlabel("Laboratorium")
        ax.bar_label(bars, padding=3)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout()
        return fig
