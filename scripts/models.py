# -*- coding: utf-8 -*-
"""Единый конфиг моделей Consultant.

Провайдер: https://api.zveno.ai/v1 (OpenAI-compatible).
  · общение в тикетах — deepseek/deepseek-v4.1-flash-1017;
  · чтение чеков (vision) — google/gemini-3-flash-preview.

Переопределение без правки кода (env или .env в корне проекта):
  DIALOG_MODELS="deepseek/deepseek-v4.1-flash-1017"
  OCR_MODELS="google/gemini-3-flash-preview"
  VISION_MODELS="..."          # старое имя, оставлено для совместимости
  RECEIPT_VISION_MODEL="..."   # ещё одно старое имя
"""
import os
from typing import List


def _models(env_name: str, default: str) -> List[str]:
    raw = (os.getenv(env_name) or "").strip() or default
    models = [m.strip() for m in raw.split(",") if m.strip()]
    if not models:
        models = [m.strip() for m in default.split(",") if m.strip()]
    return models


# ── МОДЕЛИ ПРОВАЙДЕРА ──
# Диалог и чеки больше не смешиваются: у каждой задачи своя модель.
DIALOG_DEFAULT = "deepseek/deepseek-v4.1-flash-1017"
OCR_DEFAULT = "google/gemini-3-flash-preview"

# Оставлено для совместимости со скриптами, которые читают CHEAP/PREMIUM/ALL.
CHEAP_MODELS: List[str] = [DIALOG_DEFAULT]
PREMIUM_MODELS: List[str] = [OCR_DEFAULT]
ALL_MODELS: List[str] = list(dict.fromkeys(CHEAP_MODELS + PREMIUM_MODELS))


# ── ОБЩЕНИЕ В ТИКЕТАХ (заказы) ──
DIALOG_MODELS: List[str] = _models("DIALOG_MODELS", DIALOG_DEFAULT)


# ── ПРОВЕРКА ЧЕКОВ (OCR / vision) ──
# Отдельный пул: диалоговые модели сюда не попадают. Проверка чека идёт
# молча — клиент видит только реакцию ⏳ и итоговый вердикт.
OCR_MODELS: List[str] = _models(
    "OCR_MODELS",
    os.getenv("VISION_MODELS", "").strip()
    or os.getenv("RECEIPT_VISION_MODEL", "").strip()
    or OCR_DEFAULT,
)

# Обратная совместимость со старыми скриптами/деплоями.
VISION_MODELS: List[str] = OCR_MODELS


def pool(name: str) -> List[str]:
    """Возвращает пул по имени: cheap | dialog | ocr | vision | premium | all."""
    name = (name or "").lower().strip()
    pools = {
        "cheap": CHEAP_MODELS,
        "dialog": DIALOG_MODELS,
        "ocr": OCR_MODELS,
        "vision": OCR_MODELS,
        "premium": PREMIUM_MODELS,
        "all": ALL_MODELS,
    }
    if name not in pools:
        raise ValueError(f"Неизвестный пул '{name}'. Доступны: {', '.join(pools)}")
    return list(dict.fromkeys(pools[name]))
