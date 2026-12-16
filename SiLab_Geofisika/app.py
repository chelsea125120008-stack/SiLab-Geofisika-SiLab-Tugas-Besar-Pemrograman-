import streamlit as st
import pandas as pd
from datetime import date, datetime, time, timedelta
from modules.database import Database
from modules.models import BookingService
from modules.analytics import Analytics

st.set_page_config(page_title="SiLab Geofisika", page_icon="🧭", layout="wide")
DB_PATH = "data/silab.db"
db = Database(DB_PATH)
service = BookingService(db)
analytics = Analytics(db)
LABS = ["Lab Geolistrik", "Lab Seismik", "Lab Komputasi", "Lab Petrofisika"]

st.markdown("""
<style>
.stApp {background:#F8FAFC;color:#0F172A}
section[data-testid="stSidebar"] {background:#123B40}
section[data-testid="stSidebar"] * {color:#FFFFFF}
.main-title {color:#0F172A;font-weight:800;font-size:2rem}
div[data-testid="stMetric"] {background:#FFFFFF;border:1px solid #E2E8F0;padding:14px;border-radius:12px}
.stButton>button[kind="primary"],button[kind="primary"] {background:#0284C7;border-color:#0284C7;color:white}
[data-testid="stDataFrame"] {background:#FFFFFF}
.small-note {color:#475569;font-size:.9rem}
</style>
""", unsafe_allow_html=True)

if "user" not in st.session_state:
    st.session_state.user = None


def login_screen():
    st.markdown('<div class="main-title">🧭 SiLab Geofisika</div>', unsafe_allow_html=True)
    st.write("Sistem Informasi Peminjaman Laboratorium dan Peralatan Geofisika")
    left, center, right = st.columns([1, 1.2, 1])
    with center:
        with st.container(border=True):
            st.subheader("Masuk ke akun")
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Kata sandi", type="password")
                submitted = st.form_submit_button("Masuk", type="primary", use_container_width=True)
            if submitted:
                user = db.authenticate(username, password)
                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.error("Username atau kata sandi tidak sesuai.")
        with st.expander("Akun demo untuk pengujian"):
            st.code("Admin: admin / admin123\nLaboran: laboran / lab12345\nDosen: dosen / dosen123\nMahasiswa: mahasiswa / mhs12345")
            st.caption("Ganti kata sandi akun demo sebelum digunakan untuk data sebenarnya. Akun ini hanya untuk demonstrasi tugas.")


def show_schedule():
    st.header("Jadwal Laboratorium")
    c1,c2 = st.columns([1,2])
    selected_lab = c1.selectbox("Filter laboratorium", ["Semua"]+LABS)
    week = c2.date_input("Tanggal dalam minggu", value=date.today())
    monday = week-timedelta(days=week.weekday()); sunday=monday+timedelta(days=6)
    rows = db.get_bookings(start_date=monday.isoformat(),end_date=sunday.isoformat(),statuses=["Disetujui","Menunggu","Menunggu Dosen"])
    if selected_lab != "Semua": rows=[r for r in rows if r["lab"]==selected_lab]
    if rows:
        df=pd.DataFrame(rows); df["Waktu"]=df.apply(lambda r:f'{r["start_time"]}–{r["end_time"]}',axis=1)
        df=df[["date","lab","borrower","equipment","quantity","purpose","Waktu","status"]]
        df.columns=["Tanggal","Laboratorium","Peminjam","Alat","Jumlah","Keperluan","Waktu","Status"]
        st.dataframe(df,use_container_width=True,hide_index=True)
    else: st.info("Belum ada jadwal pada minggu yang dipilih.")
    st.caption(f"Periode: {monday:%d-%m-%Y} sampai {sunday:%d-%m-%Y}")


def show_request(user):
    st.header("Ajukan Peminjaman")
    equipment_rows=db.get_equipment(active_only=True)
    if not equipment_rows:
        st.warning("Belum ada alat yang berstatus tersedia."); return
    equipment_names=[x["name"] for x in equipment_rows]
    with st.form("booking_form"):
        c1,c2=st.columns(2)
        borrower=c1.text_input("Nama peminjam",value=user["name"])
        lab=c2.selectbox("Ruang laboratorium",LABS)
        request_type=c1.selectbox("Jenis peminjaman",["Pribadi","Penelitian","Praktikum","Survei lapangan"])
        booking_date=c2.date_input("Tanggal penggunaan",min_value=date.today()+timedelta(days=2))
        start=c1.selectbox("Jam mulai",[time(h,0) for h in range(7,19)],format_func=lambda x:x.strftime("%H.%M"))
        duration=c2.selectbox("Durasi",[1,2,3,4,5,6],format_func=lambda x:f"{x} jam")
        equipment=c1.selectbox("Peralatan",equipment_names)
        quantity=c2.number_input("Jumlah alat",min_value=1,max_value=100,value=1)
        purpose=st.text_area("Keperluan peminjaman")
        advisor=st.text_input("Nama dosen pembimbing",disabled=request_type!="Penelitian")
        location=st.text_input("Lokasi survei",disabled=request_type!="Survei lapangan")
        team=st.text_area("Anggota tim",placeholder="Pisahkan nama dengan koma",disabled=request_type!="Survei lapangan")
        letter=st.text_input("Nama file / keterangan surat tugas",disabled=request_type!="Survei lapangan")
        sent=st.form_submit_button("Periksa dan kirim pengajuan",type="primary",use_container_width=True)
    if sent:
        if not borrower.strip() or not purpose.strip(): st.error("Nama dan keperluan wajib diisi."); return
        if request_type=="Penelitian" and not advisor.strip(): st.error("Nama dosen pembimbing wajib diisi untuk penelitian."); return
        if request_type=="Survei lapangan" and not location.strip(): st.error("Lokasi survei wajib diisi."); return
        start_dt=datetime.combine(booking_date,start); end_dt=start_dt+timedelta(hours=int(duration))
        values=dict(borrower=borrower.strip(),lab=lab,booking_date=booking_date.isoformat(),start_time=start_dt.strftime("%H:%M"),end_time=end_dt.strftime("%H:%M"),equipment=equipment,quantity=int(quantity),purpose=purpose.strip(),advisor_name=advisor.strip(),request_type=request_type,field_location=location.strip(),team_members=team.strip(),assignment_letter=letter.strip())
        result=service.submit_booking(**values)
        if result["ok"]:
            if request_type=="Penelitian":
                db.update_booking_status(result["id"],"Menunggu Dosen",f"Menunggu persetujuan {advisor.strip()}")
            st.success(result["message"])
        else: st.error(result["message"])


def show_advisor_approval(user):
    st.header("Persetujuan Dosen Pembimbing")
    pending=[x for x in db.get_bookings(statuses=["Menunggu Dosen"]) if x.get("advisor_name","").strip().casefold()==user["name"].strip().casefold()]
    if not pending: st.info("Tidak ada pengajuan penelitian yang menunggu persetujuan Anda.")
    for item in pending:
        with st.container(border=True):
            st.subheader(item["borrower"]); st.write(f'{item["date"]} · {item["lab"]} · {item["equipment"]} ({item["quantity"]} unit)')
            st.write(item["purpose"])
            note=st.text_input("Catatan dosen",key=f"advisor_note_{item['id']}")
            a,b=st.columns(2)
            if a.button("Setujui penelitian",key=f"advisor_yes_{item['id']}"):
                db.update_booking_status(item["id"],"Menunggu",note); st.rerun()
            if b.button("Tolak",key=f"advisor_no_{item['id']}"):
                if not note.strip(): st.warning("Isi alasan penolakan terlebih dahulu.")
                else: db.update_booking_status(item["id"],"Ditolak",note); st.rerun()


def show_approval():
    st.header("Persetujuan Laboran")
    pending=db.get_bookings(statuses=["Menunggu"])
    st.caption(f"{len(pending)} pengajuan menunggu pemeriksaan laboran")
    if not pending: st.info("Tidak ada pengajuan yang menunggu persetujuan.")
    for item in pending:
        with st.container(border=True):
            left,right=st.columns([2,1])
            with left:
                st.subheader(item["borrower"]); st.write(f'{item["lab"]} · {item["date"]} · {item["start_time"]}–{item["end_time"]}')
                st.write(f'Alat: {item["equipment"]} ({item["quantity"]} unit) · Jenis: {item.get("request_type","Pribadi")}')
                st.write(item["purpose"])
                if item.get("field_location"): st.write(f'Lokasi survei: {item["field_location"]} · Tim: {item.get("team_members","")}')
                conflict=service.find_conflict(item["lab"],item["date"],item["start_time"],item["end_time"],exclude_id=item["id"])
                if conflict: st.error(f'Bentrok dengan {conflict["purpose"]}.')
                else: st.success("Tidak ditemukan bentrok jadwal.")
            with right:
                note=st.text_area("Catatan laboran",key=f"lab_note_{item['id']}",placeholder="Wajib diisi jika ditolak")
                x,y=st.columns(2)
                if x.button("Setujui",key=f"lab_yes_{item['id']}",disabled=bool(conflict)):
                    db.update_booking_status(item["id"],"Disetujui",note.strip()); st.rerun()
                if y.button("Tolak",key=f"lab_no_{item['id']}"):
                    if not note.strip(): st.warning("Catatan penolakan wajib diisi.")
                    else: db.update_booking_status(item["id"],"Ditolak",note.strip()); st.rerun()


def show_handover(user):
    st.header("Serah Terima Peralatan")
    eligible=[x for x in db.get_bookings(statuses=["Disetujui"]) if not x["returned"] and not db.has_handover(x["id"])]
    if not eligible: st.info("Tidak ada peminjaman yang menunggu serah terima."); return
    opts={f'{x["borrower"]} · {x["equipment"]} · {x["date"]}':x for x in eligible}
    item=st.selectbox("Pilih transaksi",list(opts)); chosen=opts[item]
    st.write(f'{chosen["lab"]} · {chosen["start_time"]}–{chosen["end_time"]} · {chosen["quantity"]} unit')
    with st.form("handover_form"):
        condition=st.selectbox("Kondisi awal alat",["Baik","Ada goresan/kerusakan ringan","Perlu pemeriksaan"])
        note=st.text_area("Catatan serah terima")
        ok=st.form_submit_button("Catat serah terima",type="primary")
    if ok:
        db.save_handover(chosen["id"],user["name"],chosen["borrower"],condition,note.strip())
        st.success("Serah terima berhasil dicatat."); st.rerun()


def show_return():
    st.header("Pengembalian Alat")
    approved=[x for x in db.get_bookings(statuses=["Disetujui"]) if not x["returned"] and x["equipment"] and db.has_handover(x["id"])]
    if not approved: st.info("Belum ada alat yang siap dicatat pengembaliannya. Pastikan serah terima sudah dicatat."); return
    options={f'{x["borrower"]} · {x["equipment"]} · {x["date"]}':x for x in approved}
    item=options[st.selectbox("Pilih peminjaman",list(options))]
    deadline=datetime.combine(date.fromisoformat(item["date"]),datetime.strptime(item["end_time"],"%H:%M").time())
    if datetime.now()>deadline: st.warning("Peminjaman melewati waktu akhir yang dijadwalkan.")
    else: st.info("Masih dalam rentang waktu peminjaman.")
    with st.form("return_form"):
        st.subheader("Pemeriksaan kelengkapan")
        parts=["Unit utama","Sensor/perangkat pendukung","Kabel penghubung","Baterai dan pengisi daya"]
        checked=[st.checkbox(p,value=True,key=f"return_{item['id']}_{i}") for i,p in enumerate(parts)]
        condition=st.selectbox("Kondisi alat",["Baik","Rusak ringan","Rusak berat","Tidak lengkap"])
        note=st.text_area("Catatan / kerusakan yang ditemukan")
        save=st.form_submit_button("Simpan pengembalian",type="primary")
    if save:
        db.save_return(item["id"],checked,condition,note.strip())
        st.success("Pengembalian tercatat. Status menjadi Selesai atau Bermasalah sesuai hasil pemeriksaan."); st.rerun()


def show_equipment():
    st.header("Katalog dan Inventaris Peralatan")
    rows=db.get_equipment()
    if rows:
        df=pd.DataFrame(rows)[["name","unit_code","lab","total_units","status","specification"]]
        df.columns=["Nama alat","Kode unit","Laboratorium","Jumlah","Status","Spesifikasi"]
        st.dataframe(df,use_container_width=True,hide_index=True)
    with st.expander("Tambah / perbarui alat"):
        with st.form("equipment_form"):
            name=st.text_input("Nama alat"); code=st.text_input("Kode unit"); lab=st.selectbox("Laboratorium",LABS)
            qty=st.number_input("Jumlah unit",min_value=0,value=1); status=st.selectbox("Status",["Tersedia","Perawatan","Tidak tersedia"])
            spec=st.text_area("Spesifikasi"); guide=st.text_area("Panduan penggunaan")
            save=st.form_submit_button("Simpan alat",type="primary")
        if save:
            if not name.strip(): st.error("Nama alat wajib diisi.")
            else: db.save_equipment(name,qty,lab,code,spec,status,guide); st.success("Data alat disimpan."); st.rerun()


def show_maintenance():
    st.header("Perawatan dan Kalibrasi")
    items=db.get_equipment()
    if not items: st.info("Belum ada data alat."); return
    with st.form("maintenance_form"):
        equipment=st.selectbox("Pilih alat",items,format_func=lambda x:f'{x["name"]} — {x["unit_code"]}')
        mdate=st.date_input("Tanggal perawatan",value=date.today())
        desc=st.text_area("Kegiatan perawatan / kalibrasi")
        next_date=st.date_input("Jadwal kalibrasi berikutnya",value=date.today()+timedelta(days=365))
        status=st.selectbox("Status kegiatan",["Terjadwal","Dalam perawatan","Kalibrasi","Selesai"])
        save=st.form_submit_button("Simpan jadwal",type="primary")
    if save:
        if not desc.strip(): st.error("Deskripsi kegiatan wajib diisi.")
        else: db.save_maintenance(equipment["id"],mdate.isoformat(),desc.strip(),next_date.isoformat(),status); st.success("Jadwal perawatan disimpan."); st.rerun()
    history=db.get_maintenance()
    if history: st.dataframe(pd.DataFrame(history),use_container_width=True,hide_index=True)


def show_users():
    st.header("Manajemen Pengguna")
    st.dataframe(pd.DataFrame(db.get_users()),use_container_width=True,hide_index=True)
    with st.expander("Buat akun baru"):
        with st.form("user_form"):
            username=st.text_input("Username baru"); fullname=st.text_input("Nama lengkap")
            role=st.selectbox("Peran",["mahasiswa","dosen","laboran","admin"])
            password=st.text_input("Kata sandi (minimal 8 karakter)",type="password")
            create=st.form_submit_button("Buat akun",type="primary")
        if create:
            try:
                db.create_user(username,fullname,password,role); st.success("Akun berhasil dibuat."); st.rerun()
            except Exception as e: st.error(f"Akun gagal dibuat: {e}")


def show_analytics():
    st.header("Analisis Penggunaan Laboratorium")
    summary=analytics.lab_usage_summary()
    df=pd.DataFrame(summary)
    if df.empty: st.info("Belum tersedia data untuk dianalisis."); return
    a,b=st.columns(2); a.metric("Total pengajuan",int(df["jumlah"].sum()))
    b.metric("Laboratorium paling sering digunakan",df.sort_values("jumlah",ascending=False).iloc[0]["lab"])
    st.pyplot(analytics.plot_lab_usage(),use_container_width=True)
    stats=analytics.duration_statistics()
    if stats: st.subheader("Statistik durasi peminjaman"); st.json(stats)
    st.caption("Perhitungan menggunakan NumPy dan SciPy; grafik dibuat dengan Matplotlib.")


if not st.session_state.user:
    login_screen()
    st.stop()

user=st.session_state.user
with st.sidebar:
    st.markdown("## 🧭 SiLab Geofisika")
    st.caption(f'{user["name"]} · {user["role"].capitalize()}')
    if st.button("Keluar",use_container_width=True):
        st.session_state.user=None; st.rerun()
    st.divider()
    pages={
        "mahasiswa":["Jadwal","Ajukan Peminjaman","Riwayat Saya"],
        "dosen":["Jadwal","Persetujuan Dosen"],
        "laboran":["Jadwal","Persetujuan Laboran","Serah Terima","Pengembalian","Katalog Alat","Perawatan dan Kalibrasi","Analisis"],
        "admin":["Jadwal","Katalog Alat","Perawatan dan Kalibrasi","Manajemen Pengguna","Analisis"]
    }
    page=st.radio("Navigasi",pages[user["role"]])
    st.caption("Python · Streamlit · SQLite")

st.markdown('<div class="main-title">SiLab Geofisika</div>',unsafe_allow_html=True)
st.caption("Sistem informasi jadwal, peminjaman, persetujuan, dan pengelolaan peralatan geofisika.")
if page=="Jadwal": show_schedule()
elif page=="Ajukan Peminjaman": show_request(user)
elif page=="Riwayat Saya":
    rows=db.get_bookings(borrower=user["name"])
    if rows: st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
    else: st.info("Belum ada riwayat peminjaman.")
elif page=="Persetujuan Dosen": show_advisor_approval(user)
elif page=="Persetujuan Laboran": show_approval()
elif page=="Serah Terima": show_handover(user)
elif page=="Pengembalian": show_return()
elif page=="Katalog Alat": show_equipment()
elif page=="Perawatan dan Kalibrasi": show_maintenance()
elif page=="Manajemen Pengguna": show_users()
elif page=="Analisis": show_analytics()
