"""Salon xizmatlari katalogi.

Bu yerga o'zingizning xizmatlaringizni qo'shing / tahrirlang.
AI faqat shu ro'yxatdagi xizmatlarni tavsiya qiladi (id bo'yicha tekshiriladi).

Maydonlar:
  id            - noyob, lotin harflarda, bo'shliqsiz (AI shuni qaytaradi)
  name          - mijozga ko'rsatiladigan nom
  description_* - qisqa tavsif (AI tavsiyani asoslash uchun ishlatadi)
  price_uzs     - so'mda narx (None bo'lsa "so'rov bo'yicha" deb ko'rsatiladi)
  duration_min  - daqiqalarda (None bo'lishi mumkin)
  suitable_for  - mos teri turlari: normal, dry, oily, combination, sensitive
  targets       - qaysi muammolarga qaratilgan (erkin so'zlar, AI uchun yo'riqnoma)
  notes         - AI uchun ichki eslatma (mijozga ko'rsatilmaydi)

DIQQAT: quyidagi narxlar NAMUNA. Haqiqiy narxlaringiz bilan almashtiring.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BeautyService:
    id: str
    name: str
    description_uz: str
    description_ru: str
    price_uzs: int | None = None
    duration_min: int | None = None
    suitable_for: tuple[str, ...] = ()
    targets: tuple[str, ...] = ()
    notes: str = ""


SERVICES: tuple[BeautyService, ...] = (
    BeautyService(
        id="deep_cleansing",
        name="Deep Cleansing",
        description_uz="Teshiklarni chuqur tozalash, qora nuqtalar va ortiqcha yog'ni kamaytirish.",
        description_ru="Глубокая очистка пор, уменьшение чёрных точек и избытка жира.",
        price_uzs=250_000,
        duration_min=60,
        suitable_for=("oily", "combination", "normal"),
        targets=("qora nuqta", "kengaygan teshiklar", "yog'lanish", "xira rang"),
        notes="Faol yallig'langan toshma bo'lsa Anti-Acne Care ma'qul.",
    ),
    BeautyService(
        id="hydrating_facial",
        name="Hydrating Facial",
        description_uz="Teriga namlik va yumshoqlik beruvchi intensiv parvarish.",
        description_ru="Интенсивный уход, возвращающий коже влагу и мягкость.",
        price_uzs=280_000,
        duration_min=60,
        suitable_for=("dry", "normal", "combination"),
        targets=("quruqlik", "tarang teri", "tanglik", "xira rang", "po'stlanish"),
    ),
    BeautyService(
        id="basic_facial",
        name="Basic Facial",
        description_uz="Asosiy yuz parvarishi: tozalash, tonus, niqob, nam berish. Profilaktika uchun.",
        description_ru="Базовый уход за лицом: очищение, тонизация, маска, увлажнение. Для профилактики.",
        price_uzs=180_000,
        duration_min=45,
        suitable_for=("normal", "dry", "oily", "combination", "sensitive"),
        targets=("umumiy parvarish", "profilaktika", "teri holatini yaxshilash"),
    ),
    BeautyService(
        id="anti_acne_care",
        name="Anti-Acne Care",
        description_uz="Toshma va yog'lanishga moyil teri uchun tozalovchi va tinchlantiruvchi parvarish.",
        description_ru="Очищающий и успокаивающий уход для жирной кожи, склонной к высыпаниям.",
        price_uzs=300_000,
        duration_min=70,
        suitable_for=("oily", "combination"),
        targets=("akne", "toshma", "yallig'lanish", "qora nuqta", "yog'lanish"),
        notes="Kuchli, og'ir yallig'lanishda avval mutaxassis ko'rigi tavsiya qilinadi.",
    ),
    BeautyService(
        id="sensitive_skin_care",
        name="Sensitive Skin Care",
        description_uz="Sezgir va qizarishga moyil teri uchun yumshoq, tinchlantiruvchi parvarish.",
        description_ru="Мягкий успокаивающий уход для чувствительной кожи, склонной к покраснениям.",
        price_uzs=270_000,
        duration_min=60,
        suitable_for=("sensitive", "dry"),
        targets=("qizarish", "achishish", "sezgirlik", "tirnash"),
    ),
)

_BY_ID = {s.id: s for s in SERVICES}


def get_service(service_id: str) -> BeautyService | None:
    return _BY_ID.get(service_id)


def catalog_for_prompt(include_price: bool = False) -> str:
    """Katalogni LLM promptiga qo'yish uchun matn."""
    lines: list[str] = []
    for s in SERVICES:
        parts = [
            f"id={s.id}",
            f"nom={s.name}",
            f"tavsif={s.description_uz}",
            f"teri_turlari={','.join(s.suitable_for) or '-'}",
            f"muammolar={','.join(s.targets) or '-'}",
        ]
        if s.notes:
            parts.append(f"eslatma={s.notes}")
        if include_price:
            parts.append(f"narx={s.price_uzs if s.price_uzs else 'sorov boyicha'} UZS")
            if s.duration_min:
                parts.append(f"davomiyligi={s.duration_min} daqiqa")
        lines.append("- " + " | ".join(parts))
    return "\n".join(lines)
