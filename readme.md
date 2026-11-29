# 🥗 MenuFit - Personalized Health Food & Recipes Web Application

เว็บแอปพลิเคชันแนะนำเมนูอาหารเพื่อสุขภาพเฉพาะบุคคล พร้อมระบบจัดการสูตรอาหารและเชื่อมต่อ **Google Fit API** เพื่อดึงข้อมูลพลังงานที่เผาผลาญในแต่ละวันแบบเรียลไทม์

**ผู้จัดทำ:** นายวรายุทธ กลั่นด้วง (รหัสนักศึกษา: 111935)

---

## ✨ ฟีเจอร์หลักของระบบ (Key Features)

1. **คัดกรองเมนูอาหารตามเป้าหมายสุขภาพ (Persona-Based Filtering)**
   - **🏋️ สายสร้างกล้ามเนื้อ (Muscle Builder):** เมนูเน้นโปรตีนสูงและพลังงานเหมาะสมกับการเสริมสร้างกล้ามเนื้อ
   - **🌿 สายคุมน้ำตาล / คีโต (Keto & Diabetes Friendly):** เมนูคาร์โบไฮเดรตต่ำ ปราศจากน้ำตาล ช่วยควบคุมระดับน้ำตาลในเลือด
   - แสดงข้อมูลโภชนาการครบถ้วน (แคลอรี, โปรตีน, คาร์โบไฮเดรต, ไขมัน) พร้อมหน้าต่างแสดงวัตถุดิบและขั้นตอนการทำอย่างละเอียด
2. **เชื่อมต่อ Google Fit API (OAuth 2.0)**
   - ยืนยันตัวตนผ่านบัญชี Google เพื่อดึงค่าพลังงานที่ร่างกายเผาผลาญไปแล้วในแต่ละวัน (`com.google.calories.expended`) มาแสดงผลบนหน้าเว็บอัตโนมัติ
3. **ระบบสมาชิกและปักหมุดเมนูโปรด (Authentication & Favorites)**
   - รองรับการสมัครสมาชิกและเข้าสู่ระบบด้วย Password Hashing เพื่อความปลอดภัย
   - สมาชิกสามารถกดปุ่มหัวใจ (`❤️`) เพื่อบันทึกเมนูโปรดลงฐานข้อมูล โดยเมนูที่ถูกใจจะติดแถบพิเศษและเลื่อนขึ้นแสดงอันดับแรกเสมอ
4. **ระบบจัดการข้อมูลสำหรับผู้ดูแลระบบ (Admin CRUD)**
   - แยกสิทธิ์การเข้าถึงระหว่าง `Member` และ `Admin`
   - ผู้ดูแลระบบสามารถเพิ่มเมนูอาหารใหม่พร้อมสูตรการทำ และสามารถกดปุ่มลบเมนู (`🗑️ ลบ`) ออกจากฐานข้อมูลได้ทันที

---

## 🛠️ เครื่องมือและเทคโนโลยีที่ใช้ (Tech Stack)

- **Frontend:** HTML5, CSS3 (Dark Mode UI), Bootstrap 5.3, JavaScript (Fetch API), Google Fonts (`Kanit`)
- **Backend:** Python 3, Flask Framework, Flask-SQLAlchemy (ORM), Werkzeug Security
- **Database:** PostgreSQL 18 (`menufit_db`)
- **External API:** Google Fit REST API (Fitness v1), Google Auth OAuth 2.0 (`google-auth-oauthlib`, `google-api-python-client`)

---

## 📂 โครงสร้างไฟล์ของโปรเจกต์ (Project Structure)

```text
menufit_project/
├── app.py                  # ไฟล์หลักของเซิร์ฟเวอร์ Flask, API Routes, Database Models และ Google Fit OAuth
├── templates/
│   └── index.html          # หน้าเว็บหลัก (Frontend UI, Modals และ JavaScript Fetch API)
├── venv/                   # Virtual Environment สำหรับรันแพ็กเกจ Python
└── README.md               # เอกสารอธิบายรายละเอียดและการติดตั้งโปรเจกต์
```

---

## 🚀 ขั้นตอนการติดตั้งและรันโปรเจกต์ (Installation & Setup)

### 1. เตรียมความพร้อมของฐานข้อมูล (PostgreSQL)
1. เปิดโปรแกรม **pgAdmin 4** หรือ **psql**
2. สร้างฐานข้อมูลใหม่ชื่อ `menufit_db`:
   ```sql
   CREATE DATABASE menufit_db;
   ```
3. เปิดไฟล์ `app.py` และแก้ไขรหัสผ่าน PostgreSQL ในบรรทัดที่ 15 ให้ตรงกับเครื่องของคุณ:
   ```python
   app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:YOUR_PGADMIN_PASSWORD@localhost:5432/menufit_db'
   ```

### 2. ติดตั้ง Python Virtual Environment และไลบรารีที่จำเป็น
เปิด Terminal ในโฟลเดอร์โปรเจกต์ (`menufit_project`) แล้วรันคำสั่งตามลำดับ:

```bash
# สร้างและเปิดใช้งาน Virtual Environment (Windows)
python -m venv venv
.\venv\Scripts\activate

# ติดตั้งไลบรารีทั้งหมดที่ต้องใช้
pip install flask flask-sqlalchemy psycopg[binary] google-auth-oauthlib google-api-python-client werkzeug
```

### 3. ตั้งค่า Google Fit API (OAuth 2.0)
1. สร้างโปรเจกต์ใน [Google Cloud Console](https://console.cloud.google.com/) และเปิดใช้งาน **Fitness API**
2. สร้าง **OAuth 2.0 Client ID** (ประเภท Web application) และเพิ่ม Authorized redirect URI เป็น:
   - `http://127.0.0.1:5000/auth/google_fit/callback`
3. นำค่า `GOOGLE_CLIENT_ID` และ `GOOGLE_CLIENT_SECRET` ไปใส่ในไฟล์ `app.py` (บรรทัดที่ 50-51)
4. เพิ่มอีเมลผู้ทดสอบในหน้า **OAuth consent screen > Test users**

### 4. เริ่มต้นใช้งานเว็บแอปพลิเคชัน
รันคำสั่งใน Terminal เพื่อเปิดเซิร์ฟเวอร์ Flask (ระบบจะสร้างตาราง `users`, `foods`, `favorites` และเมนูอาหารตั้งต้น 20 เมนูให้อัตโนมัติ):

```bash
python app.py
```

เปิดเว็บเบราว์เซอร์และไปที่: **`http://127.0.0.1:5000`**

---

## 🔐 บัญชีผู้ดูแลระบบเริ่มต้น (Default Admin Account)

- **Username:** `admin`
- **Password:** `admin1234`

*(หมายเหตุ: สำหรับบัญชีผู้ใช้ทั่วไป สามารถกดสมัครสมาชิกใหม่ได้จากหน้าเว็บโดยตรง)*