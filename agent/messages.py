"""Doimiy (LLM'siz) xabarlar. Mijoz tiliga qarab tanlanadi."""
from __future__ import annotations

MESSAGES: dict[str, dict[str, str]] = {
    "uz": {
        "llm_error": "Kechirasiz, hozir biroz muammo bo'ldi. Iltimos, xabaringizni bir ozdan keyin qayta yuboring 🙏",
        "analysis_failed": "Rasmni tahlil qilishda kichik muammo chiqdi. Bir ozdan keyin istalgan xabar yozing, qayta urinib ko'ramiz 🙏",
        "photo_invalid": "Bu rasmni ocha olmadim. Iltimos, yuzingizning oddiy foto rasmini (JPG/PNG, {mb} MB gacha) yuboring.",
        "photo_download_failed": "Rasmni yuklab ololmadim. Iltimos, yana bir bor yuborib ko'ring.",
        "rate_limited": "Juda tez yozyapsiz 🙂 Bir daqiqadan keyin davom etamiz.",
        "too_long": "Xabaringiz juda uzun. Iltimos, qisqaroq yozing.",
        "unsupported": "Hozircha faqat matn va rasm qabul qila olaman. Yozib yuboring yoki yuz rasmini yuboring 🙂",
        "data_deleted": "Hamma ma'lumotlaringiz (suhbat, telefon, rasm, tahlil) o'chirildi. Xohlasangiz, /start orqali qaytadan boshlashingiz mumkin.",
        "phone_invalid": "Bu raqam noto'g'ri ko'rinyapti. Iltimos, telefon raqamingizni masalan +998 90 123 45 67 ko'rinishida yozing.",
        "retake_photo": "Rasm tahlil uchun yetarli emas ekan. Iltimos, tabiiy yorug'likda (deraza yonida), filtrsiz, yuzingiz to'liq ko'ringan yangi rasm yuboring.",
        "services_header": "Sizga mos xizmatlar:",
        "price_on_request": "narxi so'rov bo'yicha",
        "currency": "so'm",
        "minutes": "daqiqa",
        "specialist_note": "Teridagi ba'zi belgilar e'tiborga loyiq ko'rinadi. Xotirjamlik uchun dermatolog ko'rigidan o'tishni ham maslahat beraman.",
        "disclaimer": "Eslatma: bu tibbiy xulosa emas, rasm asosidagi beauty-baholash. Savol yoki qiziqish bo'lsa, shu yerda yozing 🙂",
        "no_services": "Mos xizmatni aniq tanlash uchun salon mutaxassisi bilan maslahatlashganingiz ma'qul. Savolingiz bo'lsa, shu yerda yozing 🙂",
    },
    "ru": {
        "llm_error": "Извините, сейчас небольшая заминка. Пожалуйста, отправьте сообщение чуть позже 🙏",
        "analysis_failed": "При анализе фото возникла небольшая проблема. Напишите любое сообщение чуть позже, и мы попробуем снова 🙏",
        "photo_invalid": "Не удалось открыть это фото. Пожалуйста, отправьте обычное фото лица (JPG/PNG, до {mb} МБ).",
        "photo_download_failed": "Не получилось загрузить фото. Пожалуйста, попробуйте отправить ещё раз.",
        "rate_limited": "Вы пишете слишком быстро 🙂 Продолжим через минуту.",
        "too_long": "Сообщение слишком длинное. Пожалуйста, напишите короче.",
        "unsupported": "Пока я принимаю только текст и фото. Напишите мне или отправьте фото лица 🙂",
        "data_deleted": "Все ваши данные (переписка, телефон, фото, анализ) удалены. Если захотите, начните заново через /start.",
        "phone_invalid": "Этот номер выглядит неверно. Пожалуйста, напишите номер, например +998 90 123 45 67.",
        "retake_photo": "Фото недостаточно для анализа. Пожалуйста, отправьте новое фото при естественном свете (у окна), без фильтров, чтобы лицо было видно полностью.",
        "services_header": "Подходящие вам услуги:",
        "price_on_request": "цена по запросу",
        "currency": "сум",
        "minutes": "мин",
        "specialist_note": "Некоторые признаки на коже заслуживают внимания. Для спокойствия советую также показаться дерматологу.",
        "disclaimer": "Напоминание: это не медицинское заключение, а бьюти-оценка по фото. Если есть вопросы, пишите здесь 🙂",
        "no_services": "Для точного выбора услуги лучше проконсультироваться со специалистом салона. Если есть вопросы, пишите здесь 🙂",
    },
}


def t(lang: str, key: str, **kwargs: object) -> str:
    table = MESSAGES.get(lang) or MESSAGES["uz"]
    text = table.get(key) or MESSAGES["uz"][key]
    return text.format(**kwargs) if kwargs else text
