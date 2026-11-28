# AI Beauty Consultant (Telegram)

Python 3.11+ · FastAPI · PostgreSQL · vision-capable LLM (Anthropic Claude)

## O'rnatish
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # keyin qiymatlarni to'ldiring
docker compose up -d db     # PostgreSQL
```

## Lokal ishga tushirish
**A) Polling (eng oson, domen kerak emas):**
```bash
python -m bot.polling
```
**B) Webhook (dev):**
```bash
uvicorn main:app --port 8000
cloudflared tunnel --url http://localhost:8000   # yoki: ngrok http 8000
# chiqqan https manzilni .env dagi PUBLIC_BASE_URL ga yozing va uvicorn'ni qayta ishga tushiring
```
**C) Production:** HTTPS domen + reverse proxy (Nginx/Caddy) -> `uvicorn main:app --host 127.0.0.1 --port 8000`,
`APP_ENV=production`, `PUBLIC_BASE_URL=https://bot.example.com`. Webhook ishga tushganda avtomatik o'rnatiladi.

## Perfect Corp (YouCam) Skin Analysis
`PERFECTCORP_API_KEY` ni `.env`ga qo'ysangiz, rasm avval Perfect Corp'ga yuboriladi (akne, qizarish, yog'lanish,
namlik, teshiklar, tekstura, dog'lar bo'yicha 0-100 ballar), keyin ballar + rasm vision LLM'ga beriladi va katalogdan tavsiya tuziladi.
Perfect Corp xato bersa yoki kalit bo'lmasa, tizim avtomatik faqat LLM-vision bilan ishlaydi.

## Xizmatlar katalogi
`config/services_catalog.py` faylini tahrirlang (nom, narx, tavsif, mos teri turlari).

## Maxfiylik
- `/delete` buyrug'i mijozning barcha ma'lumotini (DB + rasm) o'chiradi.
- Telefon raqami LLMga va suhbat tarixiga yuborilmaydi (maskalanadi).
- `IMAGE_ENCRYPTION_KEY` berilsa, rasmlar diskda Fernet bilan shifrlanadi.
