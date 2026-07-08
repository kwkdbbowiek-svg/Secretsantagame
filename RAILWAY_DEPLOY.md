# 🚂 Railway.app ga Deploy qilish

## 1. GitHub ga yuklash

```bash
# Loyiha papkasida
git init
git add .
git commit -m "Initial: Secret Santa Bot"

# GitHub da yangi repo yarating, keyin:
git remote add origin https://github.com/USERNAME/secret-santa-bot.git
git push -u origin main
```

> ⚠️ `.env` faylini `.gitignore` ga qo'shing — tokenlar GitHub ga chiqmasin!

---

## 2. Railway da loyiha yaratish

1. [railway.app](https://railway.app) ga kiring
2. **New Project** → **Deploy from GitHub repo**
3. Repongizni tanlang
4. **Add Service** → **PostgreSQL** qo'shing

---

## 3. Environment Variables sozlash

Railway dashboard → **Variables** bo'limiga kiring va quyidagilarni qo'shing:

| Variable       | Qiymat                        |
|----------------|-------------------------------|
| `BOT_TOKEN`    | BotFather'dan olingan token   |
| `SUPERADMIN_ID`| Sizning Telegram ID ingiz     |
| `DATABASE_URL` | Railway PostgreSQL URL (avtomatik qo'shiladi) |
| `REDIS_URL`    | Ixtiyoriy (Redis service qo'shsangiz) |

> 💡 PostgreSQL qo'shsangiz, Railway avtomatik `DATABASE_URL` ni to'ldiradi.

---

## 4. Deploy

Variables saqlangandan so'ng Railway avtomatik deploy qiladi.

Loglarni kuzatish: **Deployments** → oxirgi deploy → **View Logs**

```
✅ Ma'lumotlar bazasi tayyor.
✅ Polling boshlandi — @scaner12bot
```

Shu xabarlar chiqsa — bot ishlayapti! 🎉

---

## 5. Tekshirish

Telegram'da botingizga `/start` yuboring.

---

## Muhim eslatmalar

- Railway **free tier**da har oyda 500 soat bepul — bu yetarli
- SQLite Railway da **ishlamaydi** (fayl tizimi ephemeral) — PostgreSQL ishlatiladi
- Redis qo'shmasangiz MemoryStorage ishlatiladi — bot restart bo'lsa FSM tozalanadi
- Redis qo'shsangiz: **Add Service** → **Redis** → URL ni `REDIS_URL` ga qo'shing
