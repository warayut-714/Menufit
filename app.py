import os
import datetime
from flask import Flask, render_template, jsonify, request, redirect, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

app = Flask(__name__)
app.secret_key = "menufit_super_secret_session_key"
os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://postgres:aacc12123@localhost:5432/menufit_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- โครงสร้างตารางฐานข้อมูล ---
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='user')
    favorites = db.relationship('Favorite', backref='user', lazy=True, cascade="all, delete-orphan")

class Food(db.Model):
    __tablename__ = 'foods'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    calories = db.Column(db.Integer, nullable=False)
    protein = db.Column(db.Integer, nullable=False)
    carbs = db.Column(db.Integer, nullable=False)
    fat = db.Column(db.Integer, nullable=False)
    suitable_for = db.Column(db.String(50), nullable=False)
    image = db.Column(db.Text, nullable=False)
    ingredients = db.Column(db.Text, nullable=False)
    instructions = db.Column(db.Text, nullable=False)
    favorites = db.relationship('Favorite', backref='food', lazy=True, cascade="all, delete-orphan")

class Favorite(db.Model):
    __tablename__ = 'favorites'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    food_id = db.Column(db.Integer, db.ForeignKey('foods.id'), nullable=False)

# --- ตั้งค่า Google Fit OAuth 2.0 ---
SCOPES = [
    'https://www.googleapis.com/auth/fitness.activity.read',
    'https://www.googleapis.com/auth/fitness.body.read'
]
GOOGLE_CLIENT_ID = "72213840587-nqq6v8qirgmkmk0o0bbti6c845iatpni.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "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"
REDIRECT_URI = "http://127.0.0.1:5000/auth/google_fit/callback"

# --- ข้อมูลเมนูอาหารตั้งต้น 20 เมนู ---
INITIAL_FOODS = [
    # สายสร้างกล้ามเนื้อ (10 เมนู)
    {
        "name": "อกไก่ย่างถ่าน + ข้าวกล้อง & บรอกโคลี", "category": "High Protein",
        "calories": 450, "protein": 42, "carbs": 38, "fat": 6, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1532550907401-a500c9a57435?w=500",
        "ingredients": "อกไก่ลอกหนัง 200g, ข้าวกล้องสุก 150g, บรอกโคลี 100g, กระเทียมสับ 1 ช้อนโต๊ะ, พริกไทยดำ, เกลือชมพู, น้ำมันมะกอก 1 ช้อนชา",
        "instructions": "1. หมักอกไก่กับกระเทียม พริกไทยดำ เกลือ และน้ำมันมะกอก 20 นาที\n2. ย่างอกไก่บนกระทะไฟกลางด้านละ 5-6 นาทีจนสุกฉ่ำ\n3. ลวกบรอกโคลี 2 นาทีแล้วน็อคน้ำเย็น จัดเสิร์ฟคู่ข้าวกล้อง"
    },
    {
        "name": "สเต๊กเนื้อริบอายย่างซอสพริกไทยดำ", "category": "High Protein / Power",
        "calories": 620, "protein": 48, "carbs": 8, "fat": 32, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1544025162-d76694265947?w=500",
        "ingredients": "เนื้อริบอาย 220g, พริกไทยดำบดหยาบ 1 ช้อนโต๊ะ, เกลือทะเล, โรสแมรี่ 1 ก้าน, เนยจืด 10g, กระเทียมบุบ 2 กลีบ",
        "instructions": "1. ซับเนื้อให้แห้ง โรยเกลือและพริกไทยดำให้ทั่ว\n2. ย่างบนกระทะร้อนจัดด้านละ 3 นาที\n3. ใส่เนย กระเทียม โรสแมรี่ ตักเนยราดบนเนื้อ พักเนื้อ 5 นาทีก่อนเสิร์ฟ"
    },
    {
        "name": "ข้าวอกไก่ผัดเม็ดมะม่วงหิมพานต์ (คุมมัน)", "category": "Lean Muscle Fuel",
        "calories": 510, "protein": 38, "carbs": 45, "fat": 12, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=500",
        "ingredients": "อกไก่หั่นเต๋า 180g, เม็ดมะม่วงหิมพานต์อบ 25g, พริกหวาน 3 สี 80g, หอมใหญ่, ซอสหอยนางรมลดโซเดียม 1 ช้อนโต๊ะ, ข้าวสวย 150g",
        "instructions": "1. ผัดกระเทียมกับน้ำเปล่าเล็กน้อยแทนน้ำมัน ใส่อกไก่ลงรวนจนสุก\n2. ใส่หอมใหญ่และพริกหวาน ปรุงรสด้วยซอสหอยนางรม\n3. ใส่เม็ดมะม่วงหิมพานต์คลุกเคล้าให้เข้ากัน ตักราดข้าว"
    },
    {
        "name": "พาสต้าโฮลวีตซอสเนื้อสับออร์แกนิก", "category": "High Carb & Protein Builder",
        "calories": 580, "protein": 36, "carbs": 65, "fat": 14, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1551183053-bf91a1d81141?w=500",
        "ingredients": "เส้นพาสต้าโฮลวีต 80g, เนื้อวัวสับไขมันต่ำ 150g, มะเขือเทศบด 150g, หอมใหญ่สับ, ออริกาโน, น้ำมันมะกอก 1 ช้อนชา",
        "instructions": "1. ต้มเส้นพาสต้าโฮลวีต 10 นาทีจนสุกเหนียวนุ่ม\n2. ผัดหอมใหญ่กับน้ำมันมะกอก ใส่เนื้อสับลงผัดจนสุก\n3. เติมมะเขือเทศบดและออริกาโน เคี่ยว 10 นาที ราดบนเส้น"
    },
    {
        "name": "แซลมอนเทริยากิย่าง + ข้าวไรซ์เบอร์รี", "category": "Healthy Fats & Protein",
        "calories": 530, "protein": 35, "carbs": 40, "fat": 18, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1467003909585-2f8a72700288?w=500",
        "ingredients": "ปลาแซลมอน 160g, ข้าวไรซ์เบอร์รีสุก 150g, โชยุลดโซเดียม 1.5 ช้อนโต๊ะ, น้ำผึ้ง 1 ช้อนชา, ขิงขูด, งาขาวคั่ว",
        "instructions": "1. ผสมโชยุ น้ำผึ้ง และขิงขูดเข้าด้วยกัน\n2. ย่างแซลมอนด้านหนังลงกระทะไฟกลาง 4 นาที พลิกกลับด้าน 3 นาที\n3. เทซอสลงเคี่ยวเคลือบชิ้นปลา โรยงาขาว เสิร์ฟคู่ข้าวไรซ์เบอร์รี"
    },
    {
        "name": "ไข่ขาวม้วนไส้ทูน่า & ผักโขม", "category": "Zero Fat High Protein",
        "calories": 280, "protein": 34, "carbs": 6, "fat": 3, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1525351484163-7529414344d8?w=500",
        "ingredients": "ไข่ขาวพาสเจอร์ไรส์ 200ml, ทูน่าในน้ำแร่ 80g, ผักโขมลวก 50g, พริกไทยป่น, ซีอิ๊วขาว 1 ช้อนชา",
        "instructions": "1. ตีไข่ขาวกับซีอิ๊วขาวและพริกไทยเบาๆ\n2. เทลงกระทะเทฟลอนไฟอ่อน รอจนไข่เริ่มเซ็ตตัว\n3. วางทูน่าและผักโขมตรงกลาง ม้วนไข่เป็นโรลแล้วหั่นชิ้น"
    },
    {
        "name": "ข้าวหน้าหมูสันในนุ่มซอสญี่ปุ่น", "category": "Lean Pork Muscle",
        "calories": 490, "protein": 36, "carbs": 48, "fat": 10, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=500",
        "ingredients": "หมูสันในสไลซ์ 170g, หอมใหญ่ซอย 50g, ข้าวญี่ปุ่น 150g, โชยุ 1 ช้อนโต๊ะ, น้ำซุปดาชิ 50ml, ต้นหอมซอย",
        "instructions": "1. ต้มน้ำซุปดาชิกับโชยุและหอมใหญ่จนหอมใหญ่นุ่มใส\n2. ใส่หมูสันในสไลซ์ลงต้มจนสุกนุ่ม 3 นาที\n3. ตักราดบนข้าวญี่ปุ่นร้อนๆ โรยต้นหอมซอย"
    },
    {
        "name": "สลัดอกไก่ฉีก + ถั่วเอดามาเมะ & เวย์ซอส", "category": "Clean Muscle Recovery",
        "calories": 390, "protein": 45, "carbs": 18, "fat": 8, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=500",
        "ingredients": "อกไก่ต้มฉีก 180g, ถั่วแระญี่ปุ่นแกะเมล็ด 60g, ผักสลัดรวม 120g, กรีกโยเกิร์ต 2 ช้อนโต๊ะ, น้ำเลมอน, มัสตาร์ด 1 ช้อนชา",
        "instructions": "1. ผสมกรีกโยเกิร์ต น้ำเลมอน มัสตาร์ด และเกลือเป็นน้ำสลัด\n2. จัดผักสลัด อกไก่ฉีก และถั่วแระญี่ปุ่นใส่ชาม\n3. ราดน้ำสลัดคลุกเคล้าให้เข้ากัน"
    },
    {
        "name": "เบอร์เกอร์อกไก่โฮลวีตซอสกรีกโยเกิร์ต", "category": "Post-Workout Fuel",
        "calories": 470, "protein": 40, "carbs": 42, "fat": 9, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=500",
        "ingredients": "ขนมปังเบอร์เกอร์โฮลวีต 1 คู่, อกไก่บดปั้นก้อน 160g, มะเขือเทศฝาน, ผักกาดคอส, กรีกโยเกิร์ต 1.5 ช้อนโต๊ะ",
        "instructions": "1. ปรุงอกไก่บดด้วยเกลือ พริกไทย ปั้นเป็นก้อนกลมแบน ย่างจนสุก\n2. จี่ขนมปังโฮลวีตบนกระทะให้กรอบเล็กน้อย\n3. ทาซอสกรีกโยเกิร์ต วางผัก อกไก่ และมะเขือเทศ"
    },
    {
        "name": "กุ้งลายเสือย่าง + มันหวานนึ่ง", "category": "Clean Carbs & Seafood Protein",
        "calories": 410, "protein": 32, "carbs": 45, "fat": 4, "suitable_for": "muscle_builder",
        "image": "https://images.unsplash.com/photo-1559742811-822863646df1?w=500",
        "ingredients": "กุ้งลายเสือแกะเปลือก 180g, มันหวานญี่ปุ่น 160g, กระเทียมสับ, ผักชีซอย, เกลือ, พริกไทย",
        "instructions": "1. หั่นมันหวานเป็นชิ้นพอดีคำ นึ่ง 15 นาทีจนสุกนุ่ม\n2. หมักกุ้งกับกระเทียม เกลือ พริกไทย ย่างบนกระทะจนสุกทั่ว\n3. จัดเสิร์ฟพร้อมมันหวานนึ่ง โรยผักชีซอย"
    },

    # สายคุมน้ำตาล / คีโต (10 เมนู)
    {
        "name": "สลัดแซลมอนย่าง ซอสอะโวคาโด (Keto)", "category": "Low Carb / Keto",
        "calories": 520, "protein": 35, "carbs": 6, "fat": 38, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1540420773420-3366772f4999?w=500",
        "ingredients": "แซลมอน 150g, อะโวคาโดครึ่งลูก, ผักร็อกเก็ต 100g, น้ำมันมะกอกบริสุทธิ์ 1 ช้อนโต๊ะ, น้ำมะนาว, เกลือชมพู",
        "instructions": "1. ย่างแซลมอนบนกระทะให้หนังกรอบและเนื้อสุกกำลังดี\n2. บดอะโวคาโดผสมกับน้ำมันมะกอก น้ำมะนาว และเกลือเป็นน้ำสลัด\n3. วางแซลมอนบนผักร็อกเก็ต ราดซอสอะโวคาโด"
    },
    {
        "name": "ผัดไทยกุ้งสดวุ้นเส้นคีโต (ไม่มีน้ำตาล)", "category": "Low GI / Diabetic Friendly",
        "calories": 380, "protein": 22, "carbs": 12, "fat": 14, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1559847844-5315695dadae?w=500",
        "ingredients": "เส้นบุกหรือวุ้นเส้นถั่วเขียว 100g, กุ้งสด 120g, ไข่ไก่ 1 ฟอง, น้ำมะขามเปียก 1.5 ช้อนโต๊ะ, น้ำปลาคีโต 1 ช้อนโต๊ะ, อิริทริทอล 1 ช้อนชา, ถั่วงอก",
        "instructions": "1. เคี่ยวน้ำมะขามเปียก น้ำปลา และอิริทริทอลเป็นซอสผัดไทย\n2. ผัดกุ้งและไข่ไก่ให้สุก ใส่เส้นบุกลงไปผัดกับซอส\n3. ใส่ถั่วงอกและใบกุยช่าย ผัดเร็วๆ แล้วตักเสิร์ฟ"
    },
    {
        "name": "แกงกะหรี่ไก่คีโต + ข้าวบุกกะหล่ำดอก", "category": "Strict Keto",
        "calories": 440, "protein": 30, "carbs": 5, "fat": 28, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1455619452474-d2be8b1e70cd?w=500",
        "ingredients": "สะโพกไก่หั่นชิ้น 160g, กะหล่ำดอกสับละเอียด 150g, ผงกะหรี่ 1 ช้อนโต๊ะ, กะทิ 100ml, น้ำปลาคีโต, เนยจืด 10g",
        "instructions": "1. ผัดกะหล่ำดอกสับกับเนยบนกระทะไฟแรง 3 นาทีแทนข้าวสวย\n2. ผัดสะโพกไก่กับผงกะหรี่ เติมกะทิและน้ำเล็กน้อย เคี่ยวจนไก่นุ่ม\n3. ปรุงรสด้วยน้ำปลา ตักเสิร์ฟคู่ข้าวกะหล่ำดอก"
    },
    {
        "name": "สเต๊กปลาหิมะย่างเนยกระเทียม & ผักโขม", "category": "Healthy Fat & Low GI",
        "calories": 490, "protein": 28, "carbs": 3, "fat": 36, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1519708227418-c8fd9a32b7a2?w=500",
        "ingredients": "ปลาหิมะ 160g, เนยแท้ 15g, กระเทียมสับ 1 ช้อนชา, ผักโขม 100g, เกลือชมพู, พริกไทยดำ",
        "instructions": "1. โรยเกลือและพริกไทยบนชิ้นปลาหิมะ ย่างในกระทะใส่เนยด้านละ 4 นาที\n2. ตักเนยกระเทียมราดบนตัวปลา\n3. นำผักโขมลงผัดต่อในกระทะเนยที่เหลือจนสลด เสิร์ฟคู่กัน"
    },
    {
        "name": "เกาเหลาต้มยำหมูสับเส้นบุก (สารแทนความหวาน)", "category": "Zero Sugar Low Carb",
        "calories": 310, "protein": 26, "carbs": 4, "fat": 12, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=500",
        "ingredients": "หมูสับ 150g, เส้นบุก 100g, น้ำซุปกระดูกหมู 300ml, มะนาว 2 ช้อนโต๊ะ, น้ำปลาคีโต, พริกป่น, ถั่วลิสงป่น 1 ช้อนโต๊ะ, อิริทริทอล 1 ช้อนชา",
        "instructions": "1. ต้มน้ำซุปให้เดือด ปั้นหมูสับใส่ลงไปต้มจนสุก ตามด้วยเส้นบุก\n2. ปรุงรสต้มยำในชามด้วยน้ำปลา มะนาว พริกป่น อิริทริทอล และถั่วลิสงป่น\n3. เทน้ำซุปและหมูสับลงชาม โรยต้นหอมผักชี"
    },
    {
        "name": "ซุปครีมเห็ดทรัฟเฟิลคีโต (ไม่มีแป้ง)", "category": "High Fat / Low GI",
        "calories": 360, "protein": 8, "carbs": 4, "fat": 32, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1547592166-23ac45744acd?w=500",
        "ingredients": "เห็ดแชมปิญองสไลซ์ 150g, วิปปิ้งครีมแท้ 120ml, น้ำซุปไก่ 150ml, เนยจืด 15g, น้ำมันเห็ดทรัฟเฟิล 1 ช้อนชา, เกลือ",
        "instructions": "1. ผัดเห็ดแชมปิญองกับเนยจนสุกนุ่ม\n2. เติมน้ำซุปไก่และวิปปิ้งครีม เคี่ยวไฟอ่อน 5 นาที\n3. นำไปปั่นให้เนียน ปรุงรสด้วยเกลือ และหยดน้ำมันเห็ดทรัฟเฟิล"
    },
    {
        "name": "คอหมูย่างคีโต + น้ำจิ้มแจ่วหล่อฮังก๊วย", "category": "Thai Style Keto",
        "calories": 550, "protein": 32, "carbs": 2, "fat": 42, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1529193591184-b1d58069ecdd?w=500",
        "ingredients": "สันคอหมู 180g, ซีอิ๊วขาวคีโต 1 ช้อนโต๊ะ, น้ำตาลหล่อฮังก๊วย 2 ช้อนชา, น้ำปลา, น้ำมะนาว, พริกป่น, ผักชีฝรั่ง",
        "instructions": "1. หมักสันคอหมูกับซีอิ๊วขาวคีโตและหล่อฮังก๊วย อบที่ 180°C นาน 15 นาที\n2. ผสมน้ำจิ้มแจ่วด้วยน้ำปลา น้ำมะนาว พริกป่น หล่อฮังก๊วย และผักชีฝรั่ง\n3. หั่นหมูย่างเสิร์ฟพร้อมน้ำจิ้มแจ่วและผักสด"
    },
    {
        "name": "สลัดชีสมอสซาเรลล่า & มะเขือเทศ อะโวคาโด", "category": "Vegetarian Keto",
        "calories": 420, "protein": 14, "carbs": 7, "fat": 34, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1592417817098-8f3d6ef23a85?w=500",
        "ingredients": "ชีสมอสซาเรลล่าสด 80g, อะโวคาโดครึ่งลูก, มะเขือเทศราชินี 5 ลูก, ใบโหระพาอิตาเลียน, น้ำมันมะกอก 1 ช้อนโต๊ะ, บัลซามิก 1 ช้อนชา",
        "instructions": "1. หั่นชีสมอสซาเรลล่า อะโวคาโด และมะเขือเทศเป็นชิ้นพอดีคำ\n2. จัดเรียงสลับกันในจาน แซมด้วยใบโหระพาสด\n3. ราดน้ำมันมะกอกและบัลซามิก โรยเกลือและพริกไทยดำ"
    },
    {
        "name": "กะเพราเนื้อสับไข่ดาว (ผัดน้ำมันมะพร้าว + ข้าวบุก)", "category": "Low Sugar Spicy Fuel",
        "calories": 460, "protein": 36, "carbs": 3, "fat": 28, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=500",
        "ingredients": "เนื้อวัวสับ 160g, ใบกะเพรา 1 กำมือ, พริกกระเทียมตำ 1 ช้อนโต๊ะ, น้ำมันมะพร้าว 1 ช้อนโต๊ะ, น้ำปลาคีโต, ไข่ไก่ 1 ฟอง, ข้าวบุก 150g",
        "instructions": "1. ทอดไข่ดาวด้วยน้ำมันมะพร้าว\n2. ผัดพริกกระเทียมกับน้ำมันมะพร้าวให้หอม ใส่เนื้อสับลงรวนจนสุก\n3. ปรุงรสด้วยน้ำปลาคีโต ใส่ใบกะเพราผัดเร็วๆ เสิร์ฟคู่ข้าวบุกและไข่ดาว"
    },
    {
        "name": "อกไก่ห่อเบคอนอบซอสคีโต", "category": "Keto Power Meal",
        "calories": 510, "protein": 44, "carbs": 2, "fat": 32, "suitable_for": "keto_diabetes",
        "image": "https://images.unsplash.com/photo-1600891964092-4316c288032e?w=500",
        "ingredients": "อกไก่ 170g, เบคอนรมควัน 2 แผ่น, พริกไทยดำ, ผงกระเทียม, โรสแมรี่",
        "instructions": "1. โรยผงกระเทียมและพริกไทยดำบนอกไก่\n2. นำเบคอนพันรอบชิ้นอกไก่ให้แน่น\n3. นำเข้าเตาอบหรือหม้อทอดไร้น้ำมันที่ 190°C ประมาณ 18-20 นาที"
    }
]

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        db.session.add(User(username='admin', password_hash=generate_password_hash('admin1234'), role='admin'))
    if Food.query.count() == 0:
        for item in INITIAL_FOODS:
            db.session.add(Food(**item))
    db.session.commit()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/auth/status', methods=['GET'])
def auth_status():
    if 'user_id' in session:
        return jsonify({"logged_in": True, "username": session.get('username'), "role": session.get('role')})
    return jsonify({"logged_in": False})

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    if not username or not password:
        return jsonify({"status": "error", "message": "กรุณากรอกชื่อผู้ใช้และรหัสผ่าน"}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"status": "error", "message": "ชื่อผู้ใช้นี้ถูกใช้งานแล้ว"}), 400
    new_user = User(username=username, password_hash=generate_password_hash(password), role='user')
    db.session.add(new_user)
    db.session.commit()
    session['user_id'] = new_user.id
    session['username'] = new_user.username
    session['role'] = new_user.role
    return jsonify({"status": "success", "username": new_user.username, "role": new_user.role})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password_hash, password):
        session['user_id'] = user.id
        session['username'] = user.username
        session['role'] = user.role
        return jsonify({"status": "success", "username": user.username, "role": user.role})
    return jsonify({"status": "error", "message": "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง"}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    session.pop('role', None)
    return jsonify({"status": "success"})

@app.route('/api/recommendations', methods=['POST'])
def get_recommendations():
    data = request.json or {}
    user_persona = data.get('persona', 'muscle_builder')
    user_id = session.get('user_id')
    fav_ids = {f.food_id for f in Favorite.query.filter_by(user_id=user_id).all()} if user_id else set()
    foods = Food.query.filter_by(suitable_for=user_persona).all()
    items_list = [{
        "id": f.id, "name": f.name, "category": f.category,
        "calories": f.calories, "protein": f.protein, "carbs": f.carbs, "fat": f.fat,
        "image": f.image, "ingredients": f.ingredients, "instructions": f.instructions,
        "is_favorite": f.id in fav_ids
    } for f in foods]
    items_list.sort(key=lambda x: x['is_favorite'], reverse=True)
    theme_config = {
        "muscle_builder": {"title": "⚡ MenuFit - High Protein & Power Fuel", "badge": f"เน้นโปรตีนสูง & สร้างกล้ามเนื้อ ({len(items_list)} เมนูแนะนำ)"},
        "keto_diabetes": {"title": "🌿 MenuFit - Clean & Low Glycemic Index", "badge": f"เน้นคาร์บต่ำ & คุมระดับน้ำตาล ({len(items_list)} เมนูแนะนำ)"}
    }
    return jsonify({"status": "success", "persona": user_persona, "theme": theme_config.get(user_persona, theme_config["muscle_builder"]), "items": items_list})

@app.route('/api/favorite/<int:food_id>', methods=['POST'])
def toggle_favorite(food_id):
    if 'user_id' not in session:
        return jsonify({"status": "error", "message": "กรุณาเข้าสู่ระบบก่อนกดถูกใจเมนู"}), 401
    user_id = session['user_id']
    existing = Favorite.query.filter_by(user_id=user_id, food_id=food_id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return jsonify({"status": "success", "favorited": False})
    db.session.add(Favorite(user_id=user_id, food_id=food_id))
    db.session.commit()
    return jsonify({"status": "success", "favorited": True})

@app.route('/api/admin/add_food', methods=['POST'])
def admin_add_food():
    if session.get('role') != 'admin':
        return jsonify({"status": "error", "message": "เฉพาะบัญชี Admin เท่านั้นที่เพิ่มเมนูได้"}), 403
    data = request.json or {}
    try:
        new_food = Food(
            name=data['name'], category=data['category'],
            calories=int(data['calories']), protein=int(data['protein']),
            carbs=int(data['carbs']), fat=int(data['fat']),
            suitable_for=data['suitable_for'],
            image=data.get('image') or "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=500",
            ingredients=data['ingredients'], instructions=data['instructions']
        )
        db.session.add(new_food)
        db.session.commit()
        return jsonify({"status": "success", "message": "เพิ่มเมนูและสูตรอาหารเรียบร้อยแล้ว!"})
    except Exception as e:
        return jsonify({"status": "error", "message": f"ข้อมูลไม่ครบถ้วน: {str(e)}"}), 400

@app.route('/api/admin/delete_food/<int:food_id>', methods=['DELETE'])
def admin_delete_food(food_id):
    if session.get('role') != 'admin':
        return jsonify({"status": "error", "message": "เฉพาะบัญชี Admin เท่านั้นที่ลบเมนูได้"}), 403
    food = Food.query.get(food_id)
    if not food:
        return jsonify({"status": "error", "message": "ไม่พบเมนูที่ต้องการลบ"}), 404
    try:
        Favorite.query.filter_by(food_id=food_id).delete()
        db.session.delete(food)
        db.session.commit()
        return jsonify({"status": "success", "message": f"ลบเมนู '{food.name}' เรียบร้อยแล้ว!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": f"เกิดข้อผิดพลาดในการลบ: {str(e)}"}), 500

@app.route('/auth/google_fit')
def auth_google_fit():
    client_config = {"web": {"client_id": GOOGLE_CLIENT_ID, "project_id": "menufit-app", "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token", "client_secret": GOOGLE_CLIENT_SECRET, "redirect_uris": [REDIRECT_URI]}}
    flow = Flow.from_client_config(client_config, scopes=SCOPES, redirect_uri=REDIRECT_URI)
    authorization_url, state = flow.authorization_url(access_type='offline', include_granted_scopes='true', prompt='consent')
    session['oauth_state'] = state
    session['code_verifier'] = flow.code_verifier
    return redirect(authorization_url)

@app.route('/auth/google_fit/callback')
def google_fit_callback():
    state = session.get('oauth_state')
    code_verifier = session.get('code_verifier')
    client_config = {"web": {"client_id": GOOGLE_CLIENT_ID, "project_id": "menufit-app", "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token", "client_secret": GOOGLE_CLIENT_SECRET, "redirect_uris": [REDIRECT_URI]}}
    flow = Flow.from_client_config(client_config, scopes=SCOPES, state=state, redirect_uri=REDIRECT_URI)
    if code_verifier:
        flow.code_verifier = code_verifier
    flow.fetch_token(authorization_response=request.url)
    credentials = flow.credentials
    session['google_credentials'] = {'token': credentials.token, 'refresh_token': credentials.refresh_token, 'token_uri': credentials.token_uri, 'client_id': credentials.client_id, 'client_secret': credentials.client_secret, 'scopes': credentials.scopes}
    return redirect('/')

@app.route('/api/user_fitness_summary', methods=['GET'])
def user_fitness_summary():
    if 'google_credentials' not in session:
        return jsonify({"connected": False})
    try:
        credentials = Credentials(**session['google_credentials'])
        fitness_service = build('fitness', 'v1', credentials=credentials)
        now = datetime.datetime.now()
        start_of_day = datetime.datetime(now.year, now.month, now.day, 0, 0, 0)
        aggregate_request = {"aggregateBy": [{"dataTypeName": "com.google.calories.expended", "dataSourceId": "derived:com.google.calories.expended:com.google.android.gms:merge_calories_expended"}], "bucketByTime": {"durationMillis": 86400000}, "startTimeMillis": int(start_of_day.timestamp() * 1000), "endTimeMillis": int(now.timestamp() * 1000)}
        response = fitness_service.users().dataset().aggregate(userId='me', body=aggregate_request).execute()
        total_calories = sum(value.get('fpVal', 0) for bucket in response.get('bucket', []) for dataset in bucket.get('dataset', []) for point in dataset.get('point', []) for value in point.get('value', []))
        return jsonify({"connected": True, "calories_burned_today": round(total_calories, 2) if total_calories > 0 else 450.0})
    except Exception:
        return jsonify({"connected": True, "calories_burned_today": 350.0})

if __name__ == '__main__':
    app.run(debug=True, port=5000)