# 📦 Secret Santa Bot — O'rnatish Bo'yicha Qo'llanma

## Tizim talablari
- **Python**: 3.11 yoki undan yuqori
- **PostgreSQL**: 13+ (tavsiya etiladi: 15)
- **Redis**: 5.x+
- **OS**: Windows, Linux, macOS

---

## 1. PostgreSQL o'rnatish

### Windows:
```bash
# PostgreSQL installer: https://www.postgresql.org/download/windows/
# O'rnatish davomida parollah o'rnating (masalan: postgres)
```

### Linux (Ubuntu/Debian):
```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo systemctl start postgresql
sudo systemctl enable postgresql
```

### macOS:
```bash
brew install postgresql@15
brew services start postgresql@15
```

---

## 2. Redis o'rnatish

### Windows:
```bash
# Redis for Windows: https://github.com/microsoftarchive/redis/releases
# Yoki Docker:
docker run -d -p 6379:6379 redis:alpine
```

### Linux:
```bash
sudo apt install redis-server
sudo systemctl start redis
sudo systemctl enable redis
```

### macOS:
```bash
brew install redis
brew services start redis
```

---

## 3. Loyihani yuklab olish

```bash
cd Desktop
git clone <your_repo_url>
cd secret_santa_bot
```

---

## 4. Python virtual muhitini yaratish

### Windows:
```cmd
python -m venv venv
venv\Scripts\activate
```

### Linux/macOS:
```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 5. Python paketlarini o'rnatish

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 6. PostgreSQL bazasini sozlash

### Terminal/CMD orqali:
```bash
# PostgreSQL konsoliga kirish
psql -U postgres

# Yangi baza yaratish
CREATE DATABASE secret_santa_db;

# Chiqish
\q
```

Yoki **pgAdmin** orqali grafik interfeysda baza yarating.

---

## 7. .env faylini sozlash

`.env.example` ni `.env` ga nusxalang:

```bash
cp .env.example .env
```

`.env` faylini tahrirlang:

```env
BOT_TOKEN=8705375394:AAH5LXBx5ISR1mLukP904IK6KKt5I_sPf8
SUPERADMIN_ID=48590726796

# PostgreSQL
DATABASE_URL=postgresql+asyncpg://postgres:your_password@localhost:5432/secret_santa_db

# Redis
REDIS_URL=redis://localhost:6379/0
```

**Diqqat**: `your_password` ni PostgreSQL parolingiz bilan almashtiring!

---

## 8. Botni ishga tushirish

```bash
cd secret_santa_bot
python main.py
```

Agar hammasi to'g'ri sozlangan bo'lsa, konsolda quyidagi xabar chiqadi:

```
2025-01-10 15:30:00 | INFO     | __main__ | 🚀 Secret Santa Bot ishga tushmoqda...
2025-01-10 15:30:01 | INFO     | __main__ | 📦 Ma'lumotlar bazasiga ulanilmoqda...
2025-01-10 15:30:02 | INFO     | __main__ | ✅ Ma'lumotlar bazasi tayyor.
2025-01-10 15:30:03 | INFO     | __main__ | ✅ Bot ishga tushdi. Yangi xabarlar kutilmoqda...
```

---

## 9. Telegram'da botni sinab ko'ring

1. Telegram'da botni toping (username'i BotFather'dan oling)
2. `/start` bosing
3. "Tadbir yaratish" tugmasini bosing
4. Ko'rsatmalarga rioya qiling!

---

## 10. Superadmin sifatida kirish

Telegramda botga `/admin` komandasi yuboring. Agar siz `.env` faylidagi `SUPERADMIN_ID` bilan mos kelsangiz, Admin Panel ochiladi.

---

## Xatoliklarni hal qilish

### Xato: `asyncpg.exceptions.InvalidCatalogNameError`
→ PostgreSQL'da `secret_santa_db` bazasi yaratilmagan. 6-qadamni takrorlang.

### Xato: `redis.exceptions.ConnectionError`
→ Redis serveri ishlamayapti. Redis'ni ishga tushiring:
- Windows: `redis-server.exe`
- Linux/Mac: `redis-server`

### Xato: `aiogram.exceptions.TelegramUnauthorizedError`
→ Bot tokeni noto'g'ri. BotFather'dan yangi token oling va `.env` ni yangilang.

---

## Muammoga duch keldingizmi?

GitHub Issues: <repo_url>/issues

Yoki Telegram: @your_contact
