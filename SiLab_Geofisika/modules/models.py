from datetime import datetime

class Laboratory:
    def __init__(self, name, equipment_capacity=0):
        self.name = name
        self._equipment_capacity = int(equipment_capacity)

    @property
    def equipment_capacity(self):
        return self._equipment_capacity

    def has_capacity(self, requested):
        return 0 < requested <= self._equipment_capacity


class Booking:
    def __init__(self, borrower, lab, booking_date, start_time, end_time, purpose):
        self.borrower, self.lab, self.booking_date = borrower, lab, booking_date
        self.start_time, self.end_time, self.purpose = start_time, end_time, purpose

    def validate(self):
        if not all([self.borrower.strip(), self.lab.strip(), self.purpose.strip()]):
            raise ValueError("Nama, laboratorium, dan keperluan harus diisi.")
        start, end = datetime.strptime(self.start_time, "%H:%M"), datetime.strptime(self.end_time, "%H:%M")
        if end <= start:
            raise ValueError("Jam selesai harus lebih besar daripada jam mulai.")
        if start.hour < 7 or end.hour > 19:
            raise ValueError("Jam peminjaman harus berada pada rentang 07.00–19.00.")
        return True


class BookingService:
    def __init__(self, database):
        self.database = database

    @staticmethod
    def overlaps(start_a, end_a, start_b, end_b):
        return start_a < end_b and end_a > start_b

    def find_conflict(self, lab, booking_date, start_time, end_time, exclude_id=None):
        records = self.database.get_bookings(start_date=booking_date, end_date=booking_date, statuses=["Disetujui", "Menunggu"])
        for record in records:
            if record["lab"] == lab and record["id"] != exclude_id and self.overlaps(start_time,end_time,record["start_time"],record["end_time"]):
                return record
        return None

    def available_equipment(self, equipment, booking_date, start_time, end_time):
        total = self.database.equipment_total(equipment)
        records = self.database.get_bookings(start_date=booking_date,end_date=booking_date,statuses=["Disetujui","Menunggu"])
        used = sum(int(r["quantity"]) for r in records if r["equipment"] == equipment and self.overlaps(start_time,end_time,r["start_time"],r["end_time"]))
        return max(total-used,0)

    def submit_booking(self, **values):
        booking = Booking(values["borrower"],values["lab"],values["booking_date"],values["start_time"],values["end_time"],values["purpose"])
        try: booking.validate()
        except ValueError as error: return {"ok":False,"message":str(error)}
        if int(values["quantity"]) < 1: return {"ok":False,"message":"Jumlah alat minimal satu unit."}
        conflict = self.find_conflict(values["lab"],values["booking_date"],values["start_time"],values["end_time"])
        if conflict: return {"ok":False,"message":f"Jadwal bentrok dengan {conflict['purpose']} ({conflict['start_time']}–{conflict['end_time']})."}
        available = self.available_equipment(values["equipment"],values["booking_date"],values["start_time"],values["end_time"])
        if int(values["quantity"]) > available: return {"ok":False,"message":f"Alat tidak mencukupi. Tersedia {available} unit."}
        booking_id = self.database.insert_booking(values)
        return {"ok":True,"id":booking_id,"message":"Pengajuan berhasil disimpan dan menunggu persetujuan."}
