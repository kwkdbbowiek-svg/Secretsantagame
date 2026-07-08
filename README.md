# 🎅 Secret Santa Telegram Bot

Guruhlarsiz, faqat shaxsiy chatda ishlaydigan to'liq **Secret Santa** boti.

## Texnologiyalar
| Texnologiya | Versiya |
|---|---|
| Python | 3.11+ |
| aiogram | 3.7.0 |
| PostgreSQL + AsyncSQLAlchemy | 2.0.30 |
| Redis (FSM) | 5.x |

---

## Loyiha strukturasi
```
secret_santa_bot/
├── main.py                    ← Kirish nuqtasi
├── config.py                  ← Sozlamalar (pydantic-settings)
├── requirements.txt
├── .env                       ← Muhit o'zgaruvchilari
├── .env.example
│
├── database/
│   ├── __init__.py
│   ├── engine.py              ← AsyncEngine, session maker
│   └── models.py              ← User, Event, Participant modellari
│
├── services/
│   ├── __init__.py
│   └── santa_algorithm.py    ← Derangement algoritmi
│
├── handlers/
│   ├── __init__.py
│   ├── start.py              ← /start, asosiy menyu
│   ├── event_creation.py     ← Tadbir yaratish, ishtirokchi qo'shish, qura
│   └── admin.py              ← Superadmin panel
│
├── keyboards/
│   ├── __init__.py
│   └── inline.py             ← Barcha inline tugmalar
│
└── middlewares/
    ├── __init__.py
    └── db_middleware.py      ← Har so'rov uchun DB session
```

---

## O'rnatish

### 1. Talablar
- Python 3.11+
- PostgreSQL
- Redis

### 2. Virtual muhit
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate
```

### 3. Dependencylar
```bash
pip install -r requirements.txt
```

### 4. .env faylini sozlash
```bash
cp .env.example .env
```
`.env` faylini oching va quyidagilarni to'ldiring:
```env
BOT_TOKEN=your_bot_token
SUPERADMIN_ID=your_telegram_id
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/secret_santa_db
REDIS_URL=redis://localhost:6379/0
```

### 5. PostgreSQL bazasini yaratish
```bash
createdb secret_santa_db
```
Yoki pgAdmin orqali `secret_santa_db` nomli baza yarating.

### 6. Botni ishga tushirish
```bash
cd secret_santa_bot
python main.py
```

---

## Botdan foydalanish

### Oddiy foydalanuvchi uchun:
1. `/start` — Botni ishga tushirish
2. **Tadbir yaratish** → Tadbir nomini kiriting
3. **Ishtirokchi qo'shish** → Ism-familiya va username kiriting
4. Kamida 3 ta ishtirokchi qo'shgandan so'ng...
5. **Qura tashlash** → Tasdiqlang
6. Bot avtomatik barcha ishtirokchilarga xabar yuboradi!

### Superadmin uchun:
- `/admin` — Admin panelni ochish
- Statistika, ommaviy xabar, tadbirlarni boshqarish

---

## Algoritm haqida

`services/santa_algorithm.py` da **Derangement** algoritmi ishlatilgan:

- ✅ Hech kim o'ziga o'zi sovg'a bermaydi
- ✅ Hech qanday juftlik yo'q (A→B bo'lsa, B→A bo'lmaydi)  
- ✅ Natija **bitta uzluksiz zanjir**: A→B→C→D→A

Fisher-Yates shuffle + tekshiruv tsikli (maks 10,000 urinish).
