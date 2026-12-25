# JAMOLDDINOV.AI — Telegram bot + Django admin

## Muhim
Bu loyiha ishga tushadigan boshlang'ich MVP. Menyular, foydalanuvchini bazaga yozish, tariflarni admin paneldan boshqarish va asosiy bo'limlar mavjud. Haqiqiy to'lov provayderi, kursga avtomatik ruxsat berish, referal hisob-kitobi va admin orqali ikki tomonlama chat keyingi bosqichda integratsiya qilinadi.

## 1. O'rnatish
Python 3.11 yoki 3.12 tavsiya qilinadi.

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env` faylida `BOT_TOKEN` qiymatiga @BotFather tokenini, `ADMIN_ID` qiymatiga
xarid so'rovlarini oladigan Telegram admin ID sini kiriting. Tokenni hech kimga
yubormang. Bir nechta admin uchun `ADMIN_ID` ni bo'sh qoldirib,
`ADMIN_IDS=123,456` dan foydalanish mumkin.

## 2. Django bazasi va admin
```powershell
python manage.py makemigrations academy
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```
Admin: http://127.0.0.1:8000/admin/

Migratsiya uchta boshlang'ich tarifni (`START`, `PLUS`, `PREMIUM`) yaratadi. Ularning
narxi, tavsifi va faolligini `CoursePlan` bo'limida o'zgartiring; bot tariflar
menyusini bazadan har safar yangilab oladi.

Kurs lavhalarini admin paneldagi `Course previews` bo'limiga qo'shing. Telegram
video `file_id` sini va sarlavhasini kiriting hamda lavhani faol qiling.

## 3. Telegram botni ishga tushirish
Yangi terminal oching, virtual muhitni faollashtiring:
```powershell
python -m bot.run
```

## Ultra admin panel
Admin `/start` dan keyin Telegram ichida 2 ustunli boshqaruv paneli ochiladi.
Tariflar, o‘quvchilar, darslar, hamyon, statistika, xabarlar, kanallar, premium
xizmatlar va bot sozlamalari admin callback/Telegram FSM orqali boshqariladi.

## 4. Telegram admin
`.env` ichida `ADMIN_ID=<telegram_id>` yoki bir nechta admin uchun
`ADMIN_IDS=123,456` kiriting. `/start` admin ID bilan mos kelsa, bot avtomatik
admin panelni ochadi.

## 5. Asosiy boshqaruv
- Tariflar, narxlar, tavsiflar: Django Admin → Course plans
- To‘lov cheklari: Telegram admin panel → To‘lovlarni boshqarish
- Hamyon to‘ldirishlari: Django Admin → Wallet transactions
- Karta: Django Admin → Card settings yoki Telegram admin → Karta sozlamalari
- Darslar: Django Admin → Lessons
- Yopiq kanallar: Django Admin → Course channels
- Premium murojaatlar: Django Admin → Premium requests

## 4. Android / VSCodeDroid
Loyiha Android'da ishlashi Python va Django/aiogram uchun mos Python muhiti hamda terminal talab qiladi. VSCodeDroid ichida Python interpreter va paket o'rnatish ishlamasa, loyiha kompyuter yoki Python qo'llab-quvvatlaydigan hostingda ishga tushiriladi.

## 5. Xavfsizlik
- `.env` faylini GitHub'ga yuklamang.
- Bot tokenini chatga yoki skrinshotga joylamang.
- `DJANGO_DEBUG=False` va kuchli `DJANGO_SECRET_KEY` ni serverga chiqarishdan oldin sozlang.
