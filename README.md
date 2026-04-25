# UmidjonAcademy Bot — Koyeb + Supabase Deploy

## Kerakli narsalar (ikkalasi ham bepul)
- Koyeb hisobi: koyeb.com
- Supabase hisobi: supabase.com
- GitHub hisobi

---

## 1-QADAM: Supabase (PostgreSQL baza)

1. supabase.com ga kiring → "New project" bosing
2. Nom yozing, parol o'ylang (eslab qoling!), region: Singapore (yaqinroq)
3. Loyiha yaratilishini kuting (1-2 daqiqa)
4. Settings → Database → Connection string → "URI" ni tanlang
5. Mana bunday ko'rinadi:
   postgresql://postgres:[PASSWORD]@db.[REF].supabase.co:5432/postgres
6. [PASSWORD] o'rniga o'zingizni parolni yozing — bu sizning DATABASE_URL

---

## 2-QADAM: GitHub ga yuklash

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/USERNAME/umidjonacademy.git
git push -u origin main
```

---

## 3-QADAM: Koyeb deploy

1. app.koyeb.com ga kiring → "Create Service"
2. "GitHub" ni tanlang → reponi ulang
3. Service type: "Worker" (HTTP emas!)
4. Build: "Dockerfile" avtomatik topiladi
5. Run command: python main.py

### Environment Variables qo'shing:
- BOT_TOKEN = tokeningiz
- ADMIN_ID = telegram id raqamingiz
- DATABASE_URL = Supabase dan olingan URL

6. "Deploy" bosing

---

## ENV o'zgaruvchilari

| O'zgaruvchi | Majburiy | Tavsif |
|-------------|----------|--------|
| BOT_TOKEN   | Ha       | BotFather token |
| ADMIN_ID    | Ha       | Admin Telegram ID |
| DATABASE_URL | Ha      | Supabase PostgreSQL URL |
| LOG_FILE    | Yo'q     | Log fayli (bo'sh = console) |

---

## Mahalliy test

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# .env ni to'ldiring
python main.py
```
