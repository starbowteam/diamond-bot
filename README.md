<!--
  ════════════════════════════════════════════════════════════
  DIAMOND SHOP · diamond-bot
  Discord-магазин + тикеты + Consultant + экономика DC
  ────────────────────────────────────────────────────────────
  Дизайн: near-black фон · indigo accent · hairline-границы
  GitHub-совместимый Markdown + безопасный HTML (без <script>/<style>)
  ════════════════════════════════════════════════════════════
-->

<a id="top"></a>

<div align="center">

<img src="docs/assets/hero.svg" alt="Diamond Shop — Discord-магазин с Consultant" width="100%">

<p><i>Discord-магазин за реальные деньги + тикеты + Consultant + своя валюта <b>DC</b>,<br>кейсы, кланы, казино, BuyAll вне каталога и достижения — в одном процессе.</i></p>

<br>

<p>
<a href="https://discord.com"><img alt="Discord bot" src="https://img.shields.io/badge/Discord-Bot-5e6ad2?style=for-the-badge&logo=discord&logoColor=white"></a>
<a href="https://www.python.org/"><img alt="Python 3" src="https://img.shields.io/badge/Python-3-5e6ad2?style=for-the-badge&logo=python&logoColor=white"></a>
<a href="https://docs.disnake.dev/"><img alt="disnake 2.12.1+" src="https://img.shields.io/badge/disnake-%E2%89%A52.12.1-5e6ad2?style=for-the-badge"></a>
<a href="https://www.sqlite.org/"><img alt="SQLite" src="https://img.shields.io/badge/SQLite-embedded-5e6ad2?style=for-the-badge&logo=sqlite&logoColor=white"></a>
<a href="https://platform.openai.com/docs/api-reference"><img alt="OpenAI-compatible LLM" src="https://img.shields.io/badge/LLM-OpenAI--compatible-5e6ad2?style=for-the-badge"></a>
<a href="https://python-pillow.org/"><img alt="Pillow" src="https://img.shields.io/badge/Render-Pillow-5e6ad2?style=for-the-badge"></a>
<img alt="OCR vision + PyMuPDF" src="https://img.shields.io/badge/OCR-vision%20%2B%20PyMuPDF-5e6ad2?style=for-the-badge">
<img alt="Consultant" src="https://img.shields.io/badge/AI--manager-%D0%B2%D1%82%D0%BE%D1%80%D0%BE%D0%B9%20%D0%B1%D0%BE%D1%82-5e6ad2?style=for-the-badge">
<img alt="Status active" src="https://img.shields.io/badge/status-active-4cb782?style=for-the-badge">
</p>

<p><sub>Diamond Coins (DC) · реальные рубли ₽ · PNG-чеки · авто-подтверждение оплаты · persistent views</sub></p>

<br>

<img src="docs/assets/divider.svg" alt="" width="80%">

</div>

<br>

<a id="nav"></a>

## ◆ Навигация

<div align="center">

<table>
<tr>
<td width="33%" valign="top">

<b>Проект</b><br>
<a href="#about">Что это</a><br>
<a href="#metrics">Цифры проекта</a><br>
<a href="#architecture">Архитектура</a><br>
<a href="#two-bots">Боты</a><br>
<a href="#structure">Структура репозитория</a>

</td>
<td width="33%" valign="top">

<b>Consultant & заказы</b><br>
<a href="#ai-manager">Consultant</a><br>
<a href="#order">Заказ за реальные деньги</a><br>
<a href="#discounts">Глобальные скидки</a><br>
<a href="#invoices">Счета и чеки</a><br>
<a href="#catalog">Витрина и автозаказ</a>

</td>
<td width="33%" valign="top">

<b>Экономика & интерфейсы</b><br>
<a href="#economy">DC-экономика</a><br>
<a href="#clans">Кланы</a><br>
<a href="#cases">Кейсы</a><br>
<a href="#buyall">BuyAll вне каталога</a><br>
<a href="#achievements">Достижения & квесты</a><br>
<a href="#panels">Панели & команды</a>

</td>
</tr>
<tr>
<td valign="top"><a href="#stack">Стек</a><br><a href="#start">Быстрый старт</a></td>
<td valign="top"><a href="#config">Конфигурация</a><br><a href="#deploy">Деплой</a></td>
<td valign="top"><a href="#tests">Тесты</a><br><a href="#security">Безопасность</a><br><a href="#faq">FAQ</a><br><a href="#license">Лицензия</a></td>
</tr>
</table>

</div>

---

<a id="about"></a>

## ◆ 01 · Что такое Diamond Shop

**Diamond Shop** — самодостаточный Discord-бот магазина на `disnake` (форк `discord.py`).
Из одной точки входа `main.py` он запускает **двух** Discord-ботов в одном `asyncio`-процессе
и держит всё состояние в **SQLite** (`data/diamond.db`) + JSON-каталоги + JSON-кэши.

<table>
<tr>
<td width="50%" valign="top">

### Для клиентов
- Заказ за <b>реальные деньги</b> через авто-тикет или <b>Consultant</b>.
- PNG-счёт + <b>автоматическая сверка чека</b> (vision-OCR + PyMuPDF для PDF).
- Своя валюта <b>Diamond Coins (DC)</b>-магазин.
- Ежедневные подарки, кейсы, казино, рефералы.
- Кланы, достижения, квесты, отзывы с наградами, BuyAll для товаров вне каталога.

</td>
<td width="50%" valign="top">

### Для персонала
- <b>Панели</b> вместо слэш-команд: экономика, стафф, тикеты, кланы, бонусы.
- <b>Системные скидки</b> — одна цифра сразу для всех тикетов.
- Модерация розыгрышей, рекламы, зарплат сотрудников.
- Аналитика магазина в <b>HTML-отчёте</b> (<code>scripts/shop_analytics.py</code>).
- Telegram-бот для оповещений и статистики.

</td>
</tr>
</table>

> **Виджет:** `💎 Diamond Shop` — тикеты создаются кнопкой, оплата приходит в личный тикет,
> Consultant отвечает первым и принимает чек. Приветствие Consultant **ровно**:
>
> <blockquote><b>Привет, я буду твоим консультантом по данному тикету, что вы хотели приобрести?</b></blockquote>

---

<a id="metrics"></a>

## ◆ 02 · Цифры проекта

<div align="center">

<table>
<tr>
<td align="center" width="20%"><h3>219</h3><sub>позиций в меню<br>real-money каталог</sub></td>
<td align="center" width="20%"><h3>28</h3><sub>SKU автозаказа<br>6 категорий</sub></td>
<td align="center" width="20%"><h3>30</h3><sub>товаров DC-Shop<br>7 категорий</sub></td>
<td align="center" width="20%"><h3>48</h3><sub>достижений<br>8 категорий × 6</sub></td>
<td align="center" width="20%"><h3>17 820</h3><sub>DC суммарно<br>за достижения</sub></td>
</tr>
<tr>
<td align="center"><h3>12</h3><sub>квестов<br>daily / weekly / once</sub></td>
<td align="center"><h3>5</h3><sub>кейсов</sub></td>
<td align="center"><h3>1</h3><sub>BuyAll-канал<br>Telegram продавцу</sub></td>
<td align="center"><h3>3</h3><sub>клана</sub></td>
<td align="center"><h3>11</h3><sub>пунктов экон-панели</sub></td>
</tr>
</table>

</div>

---

<a id="architecture"></a>

## ◆ 03 · Архитектура

Единая точка входа. Автозапуск каталога. Фоновые задачи. Persistent views (кнопки живут после рестарта).

```mermaid
flowchart TB
  subgraph ENTRY["main.py · один процесс · asyncio.gather"]
    direction TB
    MAIN["⚡ start_all()<br/>fix_stripe · auto_init · setup_commands_staff"]
  end

  MAIN --> B1
  MAIN --> B2
  MAIN --> B3

  subgraph B1["🤖 Основной бот · BOT_TOKEN"]
    direction TB
    CORE["core/bot.py<br/>события · persistent views · фоновые tasks"]
    MODS["modules/* · clan/* · bonus/*<br/>shop · systems · dc · tickets · system_discounts"]
    CORE --- MODS
  end

  subgraph B2["🧠 Consultant · AI_MANAGER_TOKEN"]
    direction TB
    AIM["modules/consultant.py<br/>тикеты · диалог · create_invoice · чеки"]
    LLM["OpenAI-compatible API<br/>DIALOG_MODELS → fallback · OCR_MODELS"]
    AIM --- LLM
  end

  subgraph B3["💼 HR / Рабочее · HHRU_TOKEN"]
    direction TB
    HR["modules/hr_bot.py<br/>панель · заявки · одобрение · роли · рефералы"]
    HRR["modules/hr_render.py<br/>Pillow-карточка зарплат"]
    HR --- HRR
  end

  B1 --> DB[(💾 SQLite<br/>data/diamond.db)]
  B2 --> DB
  B3 --> DB

  B1 --> CAT[(📚 catalog/*.json<br/>menu_* · shop_catalog)]
  B2 --> CAT
  B2 --> AO[(📦 data/autoorder_catalog.json<br/>→ таблица autoorder_catalog)]

  B1 --> RENDER["🎨 Pillow-рендеры<br/>профили · кейсы · счета · панели"]
  B2 --> RENDER
  B3 --> RENDER

  B1 -.-> TG["📨 modules/tg_bot.py<br/>Telegram-оповещения · аналитика"]
  B1 -.-> LOG["📜 log_discord · LOG_CHANNEL_ID"]
  B2 -.-> LOG
  B3 -.-> LOG
```

<a id="two-bots"></a>

### Боты — один процесс

<div align="center">

<table>
<thead>
<tr><th></th><th>🤖 Основной бот</th><th>🧠 Consultant</th><th>💼 HR / Рабочее</th></tr>
</thead>
<tbody>
<tr><td><b>Токен</b></td><td><code>BOT_TOKEN</code></td><td><code>AI_MANAGER_TOKEN</code></td><td><code>HHRU_TOKEN</code></td></tr>
<tr><td><b>Точка</b></td><td><code>core/bot.py · bot</code></td><td><code>modules/consultant.py · bot</code></td><td><code>modules/hr_bot.py · hr_bot</code></td></tr>
<tr><td><b>Что делает</b></td><td>Панели, тикеты, DC-магазин, экономика, кланы, казино, розыгрыши, отзывы, роли, логи</td><td>Диалог в тикете, выставление счёта, приём чеков, эскалация, дожим, аналитика</td><td>Панель «Рабочее»: заявки на работников, направления, одобрение владельцем, роли и префиксы, зарплаты, рефералы адвертисеров</td></tr>
<tr><td><b>Слэш-команды</b></td><td><code>/say</code>, <code>/dc_file</code></td><td>—</td><td>—</td></tr>
<tr><td><b>Категории тикетов</b></td><td>реальные деньги · Diamond Coins</td><td>реальные деньги · вопросы · (не paid/coins)</td><td>—</td></tr>
<tr><td><b>Включение</b></td><td>обязательно</td><td>опционально: нужны <code>AI_MANAGER_TOKEN</code> + <code>DIAMOND_API</code></td><td>опционально: нужен <code>HHRU_TOKEN</code></td></tr>
<tr><td><b>Запуск</b></td><td colspan="3" align="center"><code>tasks.append(main_bot.start(BOT_TOKEN))</code> + <code>asyncio.gather(..., return_exceptions=True)</code></td></tr>
</tbody>
</table>

</div>

### 4 DM-бота уведомлений

Отдельные боты только для личных уведомлений (запускаются из `main.py`, если заданы токены):

| Бот | Токен | Что отправляет |
|---|---|---|
| **Достижения** | `NOTIFY_ACHIEVEMENTS_TOKEN` | новая роль покупателя, квесты, достижения, бонусы, активность |
| **Розыгрыши** | `NOTIFY_GIVEAWAYS_TOKEN` | участие, напоминание перед концом, победа/завершение |
| **Клановая** | `NOTIFY_CLAN_TOKEN` | бонусы клана, статус сезона, итоговые выплаты |
| **Экономика** | `NOTIFY_ECONOMY_TOKEN` | начисления/списания DC, акция дня, ежедневный подарок, корзина, оплата/возврат |

- Основной бот кладёт события в очередь (`notifications/`), notify-боты доставляют в ЛС.
- Дедуп по `event_id`, команды `/start /stop /status`.
- Кнопки действий — только в `Экономика` (забрать подарок / перейти к акции).
- Сервисное меню: `Тест уведомлений` и `Тесты системы` для проверки доставки/кнопок/токенов.

### Фоновые задачи (`@tasks.loop`)

<details>
<summary><b>Основной бот</b> — раскрыть список</summary>

<br>

| Задача | Период | Что делает |
|---|---|---|
| `review_counter_task` | по расписанию | пересчёт отзывов и ролей |
| `daily_bonus_task` | сутки | клубный бонус 10 DC активным |
| `daily_deal_task` | период | обновление «Акции дня» |
| `salary_advance_task` | — | аванс сотрудникам |
| `salary_main_task` | — | зарплата сотрудникам |
| `unused_purchase_reminder_task` | — | напоминание о неиспользованных покупках |
| `daily_activity_payout_task` | сутки | выплаты за активность |
| `process_ticket_updates_task` | период | обновление эмбедов тикетов |
| `abandoned_carts_task` | период | дожим брошенных корзин |
| `ref_reward_task` | 15 мин | реф-награды адвертисерам за приглашённых |

</details>

<details>
<summary><b>Consultant</b> — раскрыть список</summary>

<br>

| Задача | Период | Что делает |
|---|---|---|
| `invoice_followup_task` | 1 мин | дожим неоплаченного счёта: 15 мин → 2 ч → сутки |
| `activity_ping_task` | 1 мин | напоминания в тикетах |
| `ads_cleanup_task` | 1 мин | удаление истёкшей рекламы |
| `analytics_task` | 24 ч | сводка по эскалациям за неделю |

</details>

---

<a id="structure"></a>

## ◆ 04 · Структура репозитория

```
diamond-bot/
├── main.py                  # единая точка входа: три бота в одном процессе
├── requirements.txt         # disnake · Pillow · aiohttp · requests · PyMuPDF
├── run.sh                   # скрипт запуска
│
├── core/
│   ├── bot.py               # события, persistent views, фоновые задачи, on_ready
│   ├── utils.py             # CONFIG, SQLite, схема БД, роли, логирование
│   ├── salary.py            # единый источник зарплат и дат выплат
│   ├── referrals.py         # реферальные ссылки, статистика и награды
│   └── catalog.py           # автозаказ: autoorder_catalog.json → таблица + auto_init
│
├── notifications/           # 4 DM-бота уведомлений: очередь, шаблоны, доставка
│
├── modules/
│   ├── consultant.py        # 🧠 второй бот: диалог, счета, чеки, дожим, OCR
│   ├── hr_bot.py            # 💼 третий бот: панель «Рабочее», заявки, одобрение
│   ├── hr_render.py         # Pillow-карточка зарплат и авансов
│   ├── system_discounts.py  # глобальные скидки + панель «Системные скидки»
│   ├── commands_tickets.py  # тикеты, политика, кнопки оплаты
│   ├── commands_staff.py    # панели персонала, зарплата, каталог
│   ├── commands_profile.py  # профиль, кейсы, подарки
│   ├── econ_panel.py        # экономическая панель (11 пунктов + скидки)
│   ├── tickets.py           # PNG-счета, generate_receipt_png
│   ├── dc.py                # Diamond Coins: начисление, траты, DC-магазин, подарок
│   ├── systems.py           # казино, рулетка, акция дня, розыгрыши, реклама
│   ├── tg_bot.py            # Telegram-бот: оповещения, статистика, аналитика
│   ├── profile_card.py      # рендер профиля
│   └── shop/                # DC-Shop: views · handlers · render · state
│
├── clan/                    # кланы: ядро, квесты, достижения, панели, кейсы, 28-дневный цикл
├── bonus/                   # акция дня
├── actions/                 # runtime-действия/ресурсы (наполняются ботом)
├── add/                     # шрифты, фоны, иконки, баннеры
├── catalog/                 # источники витрины (menu_*.json + shop_catalog.json)
├── data/                    # SQLite + автозаказ + кэши
├── docs/assets/             # визуальные ассеты README (hero.svg · divider.svg)
└── scripts/                 # модели AI, тесты, аналитика → scripts/README.md
```

---

<a id="ai-manager"></a>

## ◆ 05 · 🧠 Consultant

Второй Discord-бот живёт внутри **реальных тикетов**. Он не придумывает товары и цены —
**единственный источник цен — JSON-каталог**. При желании клиента выставляет **один счёт на всю корзину**.

### Приветствие (ровно)

```text
Привет, я буду твоим консультантом по данному тикету, что вы хотели приобрести?
```

### Диалог

```mermaid
sequenceDiagram
  autonumber
  participant C as Клиент
  participant A as Consultant
  participant K as Каталог JSON
  participant L as LLM (DIALOG_MODELS)
  participant S as Продавец

  C->>A: тикет открыт
  A->>C: точное приветствие
  C->>A: «хочу Nitro + 14 бустов»
  A->>K: сверка каждой строки (цена из каталога, qty)
  K-->>A: НАША ЦЕНА · СО СКИДКОЙ N%
  A->>L: system + история + tools (create_invoice / escalate_to_human)
  A->>C: состав корзины + итог СО СКИДКОЙ
  A->>C: «Выставить счёт на … за …?»
  C->>A: подтверждение
  A->>C: PNG-счёт + ссылка на оплату
  C->>A: чек (PNG/JPG/PDF)
  A->>L: OCR-пул (OCR_MODELS) → JSON сумма/тип
  A->>C: 💚 Оплата принята (+чаевые) → категория PAID + зовёт продавца
  A->>S: log_discord · событие · эскалация при необходимости
```

### Что умеет (карта возможностей)

<table>
<tr><td width="50%" valign="top">

<b>📦 Каталог и цены</b>
- 219 позиций из <code>catalog/menu_*.json</code>.
- Сверка каждой строки: <code>ok / ambiguous / not_found / negotiable / bad_price</code>.
- <code>kind</code>: <code>fixed / from / rate / negotiable</code>; количество <code>×N</code>.
- Цена за единицу (<code>₽/шт</code>, робуксы, Steam) → итог = ставка × qty.
- Игнор придуманных клиентом цифр; «от N» — не ниже минимума.
- Скидка из промпта <code>[СО СКИДКОЙ N%]</code>; клиенту называют <b>финальную</b> цену.
- <b>UpSell:</b> заказ ≥ 750 ₽ → 5% на всю корзину при доп-товаре (если текущая < 5%).
- <b>Торг:</b> в рублях нельзя; альтернатива — <b>200 DC</b> на баланс (DC-кэшбек).

</td>
<td width="50%" valign="top">

<b>🧾 Счета и оплата</b>
- <code>create_invoice(items[], discount_percent)</code> — корзина одним счётом.
- Сначала подтверждение, потом счёт.
- <b>Смена выбора:</b> старый счёт гасится, выставляется новый, история сохраняется.
- <code>invoice_history</code> (до 20 записей), <code>invoice_status</code>, <code>receipt_url</code>, <code>tip_amount</code>.
- PNG-счёт через <code>modules/tickets.py</code>, кнопки <code>ReceiptView</code>.
- <code>escalate_to_human</code> для продавца.
- <b>DC в реал-тикетах запрещены</b> → отправляет в DC-Shop.
- FAQ-режим в тикетах-вопросах.

</td>
</tr>
</table>

### Инструменты LLM (OpenAI `tools`, `tool_choice=auto`, `temperature=0.1`, `max_tokens=800`)

| Tool | Параметры | Что делает |
|---|---|---|
| `create_invoice` | `items[]{item_name, quantity?, price}`, `discount_percent?` | выставить счёт (1..N позиций) |
| `escalate_to_human` | `reason`, `details` | позвать продавца / передать контекст |

### Пулы моделей (`scripts/models.py`, `scripts/README.md`)

- **`DIALOG_MODELS`** — диалог в тикетах: по умолчанию `deepseek/deepseek-v4.1-flash-1017`.
- **`OCR_MODELS`** — отдельный пул для чеков (vision): по умолчанию `google/gemini-3-flash-preview`; `VISION_MODELS` / `RECEIPT_VISION_MODEL` — legacy-имена.
- Фолбэк по HTTP 404; **карантин модели 6 часов**; `mark_model_failed/ok`.
- `AI_MANAGER_BASE_URL` — любой OpenAI-compatible endpoint; ключ LLM — `DIAMOND_API` (`AI_MANAGER_API_KEY` — старое имя).
- **Анти-абьюз:** проверка спама/мата отдельным мини-запросом, кулдауны, авто-закрытие тикета.
- **Диск-предохранители:** `SESSION_MAX_FAILS`, дебаунс сообщений, блокировки на канал.
- **Аналитика:** `ai_escalations`, `ai_manager_history`, `scripts/shop_analytics.py` → HTML.

---

<a id="order"></a>

## ◆ 06 · Заказ за реальные деньги

Реальные деньги (рубли, USDT и т.д.) и **Diamond Coins** — две разные категории тикетов.
Consultant и системные скидки применяются **только** к реальным деньгам.

```mermaid
flowchart LR
  A["1. Кнопка тикета<br/>Реальные деньги / Diamond Coins"] --> B["2. Тикет + эмбед<br/>Скидка · Промокод · Оплатить · Закрыть"]
  B --> C["3. Диалог / Consultant"]
  C --> D["4. Корзина → подтверждение"]
  D --> E["5. PNG-счёт + реквизиты"]
  E --> F["6. Клиент платит"]
  F --> G["7. Чек PNG/JPG/PDF"]
  G --> H{"8. OCR + сверка ±1 ₽"}
  H -->|ok / ok_tip| I["💚 Оплата принята<br/>→ PAID-категория + продавец"]
  H -->|недоплата| J["⚠️ отказ → верный чек"]
  H -->|ошибка ×3| K["⏳ эскалация продавцу"]
```

### Шаги подробно

1. **Кнопка.** `Реальные деньги` (₽, USDT и т.д.) или `Diamond Coins`. Тикет создаётся в нужной категории, кулдаун `TICKET_COOLDOWN_SECONDS`.
2. **Скидки.** Графа «Скидка на товар» + кнопка «Скидки» + «Ввести промокод». Системная скидка — минимум для всех.
3. **Сборка корзины.** Клиент может менять товар/кол-во/состав. Показывается подсказка **«дешевле»** при переплате.
4. **Подтверждение.** «Выставить счёт на `<товар>` за `<итог со скидкой>`?» → только после «да».
5. **PNG-счёт.** `generate_receipt_png`, номер `generate_receipt_id`, состав, скидка, к оплате, реквизиты.
6. **Смена счёта.** Новый состав → `cancel_invoice` гасит старый (удаляет сообщение, если чек не присылали), **история и память не теряются**; присланный чек учитывается (уточнение, не молчаливая замена).
7. **Чек.** Картинка (PNG/JPG/WebP/BMP) или **PDF** (первая страница, PyMuPDF, 150 dpi, ≤8 МБ).
8. **Авто-сверка.** OCR-пул → JSON `{doc_type, amount, currency}`. Не путать баланс/комиссию; сумма получателя.
9. **Результат.** См. таблицу вердиктов ниже → `_auto_confirm_receipt`, перенос в `PAID_CATEGORY_ID`, выдача продавцам, лог.
10. **Дожим.** `invoice_followup_task` напоминает неоплаченный счёт.

<a id="invoices"></a>

### Вердикты по чеку (`check_receipt_amount`)

<div align="center">

| Вердикт | Условие | Действие |
|---|---|---|
| `ok` | `|paid − expected| ≤ 1 ₽` | оплата принята |
| `ok_tip` | `paid > expected + 1` | оплата принята + **чаевые** (`tip_amount`, «спасибо») |
| `amount_mismatch` | **недоплата** `paid < expected − 1` | **отказ**, запрос верного чека + эскалация |
| `invoice` | это счёт, не подтверждение | отказ + эскалация |
| `not_receipt` / `no_amount` | не подтверждение / нет суммы | отказ (до 3 попыток → эскалация) |
| `error` | не распознано / PDF / нет ключа | `⏳` + эскалация продавцу |

</div>

- **Допуск:** `RECEIPT_TOLERANCE = 1` ₽.
- **Недоплата отклоняется**; **переплата → чаевые**; банковская комиссия не считается.
- **Повторный чек** не благодарит дважды.
- **Чаевые без счёта:** перевод после эскалации/счёта без активного `invoice_sent` → фиксируются как чаевые; мусор-картинки игнорируются.
- `RECEIPT_MAX_ATTEMPTS = 3`, `RECEIPT_MAX_BYTES = 8 МБ`.
- Непонятные случаи → `escalate_to_human` → `ai_escalations` + `log_discord` + пинг `SELLER_ROLE`.

### Дожим неоплаченного счёта (`invoice_followup_task`, каждую минуту)

<div align="center">

<table>
<tr><th>Этап</th><th>Через</th><th>Текст</th></tr>
<tr><td><b>1</b></td><td><b>15 минут</b></td><td>⏰ Напоминание: счёт ещё не оплачен.</td></tr>
<tr><td><b>2</b></td><td><b>2 часа</b></td><td>🔔 Второе напоминание: счёт всё ещё ждёт оплаты.</td></tr>
<tr><td><b>3</b></td><td><b>24 часа</b></td><td>📌 Последнее напоминание… Напишите «передумал» — всё отменим.</td></tr>
</table>

</div>

`INVOICE_FOLLOWUP_STEPS = (15*60, 2*3600, 24*3600)`. Не перебивает активный диалог/менеджера. В напоминании — состав, сумма, номер заказа, просьба прислать чек.

---

<a id="discounts"></a>

## ◆ 07 · 💸 Глобальные скидки

Одна цифра — и **все тикеты сервера** (ручные + Consultant) сразу с ней.

```mermaid
flowchart LR
  P["🛠 Панель персонала<br/>единая экон-панель"] --> M["select: Выключить скидку / Поставить<br/>modal: число 0–100 без %"]
  M --> S[("settings<br/>system_discount_percent 0..100")]
  S --> F["Графа «Скидка на товар»<br/>ровно 'X% - АКЦИЯ!' / 'Не активирована'"]
  S --> D["discount = max(скидка_тикета, системная)"]
  D --> C["каталог · СО СКИДКОЙ N%"]
  D --> I["ИИ называет цену со скидкой"]
  D --> V["счёт применяет скидку"]
  M --> LOG["log_discord «Системная скидка изменена»"]
```

### Точность деталей

- **Хранение:** SQLite `settings.key = 'system_discount_percent'`, `0..100`, нормализация `int(float(...).rstrip('%'))`.
- **Формат поля:** **ровно** `X% - АКЦИЯ!` (`SYSTEM_DISCOUNT_MARK = "АКЦИЯ!"`); при `0` — `Не активирована`.
- **Системная скидка — минимум.** `discount = max(get_ticket_discount(channel), get_system_discount_percent())`. Если в тикете уже больше (промокод / купленная скидка) — **оставляем больше**.
- **Скидка на всё применяется сразу.** ИИ-каталог пересчитывается `[НАША ЦЕНА | СО СКИДКОЙ N%]`, клиенту сразу финальная сумма.
- **ИИ называет цену со скидкой.** В `create_invoice` передаётся **наша** цена; скидку применяет бот; старая цена не показывается; «скидка будет в счёте» запрещено.
- **Ограничение итога:** `final = min(max(upsell, discount), allowed, max(90, discount))`; `allowed = discount` (+5 при заказе ≥ 750 ₽). До 90% + системный остаток; **системная скидка не обрезается до 90**.
- **Купленные скидки:** при `final > discount` берётся из инвентаря (`purchases[type=discounts]`), снимается использованная, эмбед тикета обновляется.
- **Промокоды** (отдельно от системной): панель персонала + кнопка «Ввести промокод»; таблица `promo_codes`, `data/promo_codes.txt`.
- **DC-магазинные скидки** (`shop_catalog.discounts`) — отдельная механика за DC, не смешивается с системной для реальных денег.
- **Панель в стиле соседних панелей**, без эмодзи в заголовке; доступ только администрации; **Экономика Сервера + системные скидки в одной панели**.
- Persistent `DCView`; `make_econ_panel_view`; `modules.econ_panel.build_econ_embed`; `send_system_discounts_panel(channel)`.

<details>
<summary><b>Приоритет скидок — короткая шпаргалка</b></summary>

<br>

1. Системная скидка `system_discount_percent` — **минимум для всех**.
2. Скидка тикета / промокод / купленная скидка — может быть **больше** системной.
3. UpSell **+5%** при заказе ≥ 750 ₽ и текущей скидке < 5%.
4. Кап `max(90, discount)`.
5. В рублях ручную скидку **дать нельзя**; альтернатива — **DC-кэшбек**.
6. Для `₽/шт` точная цена = ставка со скидкой × количество, округление до рубля.

</details>

---

<a id="catalog"></a>

## ◆ 08 · Витрина и автозаказ

### Real-money витрина (`catalog/menu_*.json`) — 219 позиций

<div align="center">

<table>
<thead><tr><th>Файл</th><th>Категории</th><th align="right">Позиций</th></tr></thead>
<tbody>
<tr><td><code>menu_discord.json</code></td><td>Nitro · Nitro Basic · Nitro Gift · Boosts · Серверы · Шаблоны · Накрутка · Услуги</td><td align="right">44</td></tr>
<tr><td><code>menu_telegram.json</code></td><td>Звёзды · Аккаунты · Каналы · Подарки · Услуги · Premium · Прочее</td><td align="right">49</td></tr>
<tr><td><code>menu_roblox.json</code></td><td>Робуксы · Подарочные карты · Plus · Донат-паки · Аккаунты · Limiteds · Studio · Twitch</td><td align="right">47</td></tr>
<tr><td><code>menu_decoration.json</code></td><td>Аватарки · Эффекты · Наборы · Бейджики · Рамки профиля</td><td align="right">54</td></tr>
<tr><td><code>menu_spotify.json</code></td><td>Individual · Duo · Family · Student · Platinum</td><td align="right">20</td></tr>
<tr><td><code>menu_steam.json</code></td><td>Пополнение · Смена региона</td><td align="right">5</td></tr>
<tr><td><code>menu_bodesign.json</code> / <code>menu_embed.json</code></td><td>контент / embeds</td><td align="right">0</td></tr>
</tbody>
<tfoot><tr><td colspan="2"><b>Итого</b></td><td align="right"><b>219</b></td></tr></tfoot>
</table>

</div>

<details>
<summary><b>Примеры цен из автозаказа (₽)</b></summary>

<br>

| Категория | Товар | Цена | Ед. | Лимит |
|---|---|---|---|---|
| Discord | Nitro 1 Month | 460 | шт | 1 |
| Discord | Nitro 12 Month | 4410 | шт | 1 |
| Discord | Boosts 1 Week | 35 | шт | 1..14 |
| Discord | Boosts 1 Month | 45 | шт | 1..14 |
| Steam | Пополнение Steam (RUB) | 1.1 | ₽ | 100..50000 |
| Steam | Пополнение Steam (KZT) | 0.298 | ₸ | 100..50000 |
| Steam | Пополнение Steam (UAH) | 2.5 | ₴ | 100..50000 |
| Telegram | Звёзды Telegram | 1.58 | шт | 50..3000 |
| Roblox | Robux | 0.82 | шт | 100..10000 |
| Spotify | Spotify Individual | 270 | шт | 1 |

</details>

### Автозаказ (`data/autoorder_catalog.json` → `autoorder_catalog`) — 28 SKU / 6 категорий

`core/catalog.py:auto_init()` при старте создаёт файл из `DEFAULT_CATALOG`, переливает в SQLite,
возвращает количество. Пересборка из панели персонала («Каталог Автозаказа»).

<div align="center">

<table>
<thead><tr><th>Категория</th><th align="right">SKU</th><th>Примеры</th></tr></thead>
<tbody>
<tr><td>Discord</td><td align="right">12</td><td>Nitro · Nitro Basic · Gift · Trial · Activation · Boosts (1н/1м/3м)</td></tr>
<tr><td>Steam</td><td align="right">5</td><td>RUB/KZT/UAH · смена региона</td></tr>
<tr><td>Telegram</td><td align="right">3</td><td>Stars · аккаунты</td></tr>
<tr><td>Roblox</td><td align="right">4</td><td>Robux · Roblox Plus</td></tr>
<tr><td>Spotify</td><td align="right">1</td><td>Spotify Individual</td></tr>
<tr><td>Украшения Discord</td><td align="right">3</td><td>профиль · наборы · бейджики</td></tr>
<tr><td colspan="2"><b>Итого</b></td><td align="right"><b>28</b></td></tr>
</tbody>
</table>

</div>

---

<a id="economy"></a>

## ◆ 09 · 💎 DC-экономика (Diamond Coins)

Собственная серверная валюта **Diamond Coins (DC)**. Внутренние операции — без реальных денег.

### Как получить DC

<div align="center">

<table>
<thead><tr><th>Источник</th><th align="right">Награда</th><th>Условие</th></tr></thead>
<tbody>
<tr><td>Приветственный бонус</td><td align="right"><b>+50 DC</b></td><td>вход на сервер</td></tr>
<tr><td>Ежедневный подарок</td><td align="right"><b>40–100 DC</b></td><td>раз в 24 ч + серия +доп</td></tr>
<tr><td>Клубный бонус</td><td align="right"><b>+10 DC</b></td><td>активный за сутки + клуб-роль, раз в сутки</td></tr>
<tr><td>Отзывы</td><td align="right"><b>15 → 100 DC</b></td><td>лестница ниже; кулдаун 120 с; мин. длина 3</td></tr>
<tr><td>Рефералы</td><td align="right"><b>+50 DC</b></td><td>приглашённый живёт ≥ 1 ч</td></tr>
<tr><td>Акция дня</td><td align="right"><b>−30%</b></td><td>рандом-товар, 25 ч, 5 за цикл</td></tr>
<tr><td>Кейсы</td><td align="right"><b>8 → 28 000 DC</b></td><td>+ роли / бусты / скидки</td></tr>
<tr><td>Казино</td><td align="right">выигрыш</td><td>ставка 20..4000 DC</td></tr>
<tr><td>Квесты</td><td align="right"><b>20 → 500 DC</b></td><td>daily / weekly / once</td></tr>
<tr><td>Достижения</td><td align="right"><b>20 → 1000 DC</b></td><td>48 штук · всего 17 820 DC</td></tr>
<tr><td>Сезон клана</td><td align="right">распределение</td><td>28-дневный цикл</td></tr>
<tr><td>DC-кэшбек ИИ</td><td align="right"><b>+200 DC</b></td><td>альтернатива скидке при торге</td></tr>
</tbody>
</table>

</div>

### Лестница отзывов (`get_review_reward`)

| Отзывов | 0 | 1–5 | 6–10 | 11–15 | 16–20 | 21–25 | 26+ |
|---|---|---|---|---|---|---|---|
| **DC за отзыв** | 15 | 20 | 35 | 55 | 75 | 85 | 100 |

### DC-Shop (`catalog/shop_catalog.json`) — 30 товаров / 7 категорий

<div align="center">

<table>
<thead><tr><th>Категория</th><th align="right">Товаров</th><th>Примеры (цена DC)</th></tr></thead>
<tbody>
<tr><td>Скидки</td><td align="right">6</td><td>3% · 270 · 5% · 460 · 7% · 600 · 10% · 900 · 15% · 1600 · 20% · 2500</td></tr>
<tr><td>Дизайн от Diamond</td><td align="right">3</td><td>Аватарка · 135 · Баннер · 270 · Персонаж · 600</td></tr>
<tr><td>Статусные роли</td><td align="right">9</td><td>Активный · 90 · Помощник · 120 · VIP · 135 · Мега · 180 · Легенда · 210 · Новичок месяца · 225 …</td></tr>
<tr><td>Особые роли</td><td align="right">3</td><td>DC-Магнат · 500 · Кастомная · 315 · с эмодзи · 390</td></tr>
<tr><td>Реклама навсегда</td><td align="right">3</td><td>@everyone · 3200 · @here · 1600 · без пинга · 800</td></tr>
<tr><td>Реклама на 24ч</td><td align="right">3</td><td>@everyone · 800 · @here · 600 · без пинга · 350</td></tr>
<tr><td>Личный канал</td><td align="right">3</td><td>@everyone · 2900 · @here · 1600 · без пинга · 1200</td></tr>
</tbody>
<tfoot><tr><td><b>Итого</b></td><td align="right"><b>30</b></td><td></td></tr></tfoot>
</table>

</div>

- Покупки сохраняются в инвентарь (`purchases` / `user_items`), есть **неиспользованные**, напоминания, подарки.
- **Переводы** DC между пользователями, логи, антифрод, топы.
- **Подарки** через магазин.
- Профиль, баланс, история, Pillow-карточки.

### Казино (`modules/systems.py`)

- **Мин. ставка 20 · макс. 4000 DC.**
- **Рулетка монет:** проигрыш 55% · малый ×1.2 (20%) · средний ×1.5 (12%) · двойной ×2 (8%) · тройной ×3 (3%) · JACKPOT ×5 (1.5%) · MEGA JACKPOT ×10 (0.5%).
- **Блэкджек**, **монетка (орёл/решка)**, **слоты**, **страховка**.
- `apply_casino_win`, `get_multiplier`, `try_insurance`.
- Статистика, ачивки казино, **MEGA JACKPOT**.

---

<a id="clans"></a>

## ◆ 10 · Кланы

Три клана, **28-дневный цикл**, общая копилка, квесты и достижения.

<div align="center">

<table>
<thead><tr><th>Клан</th><th>Суть</th></tr></thead>
<tbody>
<tr><td><b>🎮 Мультяшности</b></td><td>Яркие, как мультфильмы. Энергия, юмор и лёгкость на подъём.</td></tr>
<tr><td><b>✨ Сияние</b></td><td>Свет звёзд в ночи. Яркие, амбициозные, недосягаемые.</td></tr>
<tr><td><b>💎 Кристализация</b></td><td>Чистота формы и холодный расчёт. Всё по полочкам.</td></tr>
</tbody>
</table>

</div>

```mermaid
flowchart LR
  U["Участник клана"] -->|вклад DC| P[("Копилка клана")]
  Q["Клановые квесты"] --> P
  U -->|активность| C["Клановые достижения"]
  P --> CYCLE{"Конец цикла · день 28"}
  CYCLE --> PAY["🏆 Распределение копилки<br/>clan_payouts · топ клан"]
  CYCLE --> NEXT["Новый цикл · season"]
```

### Клановые квесты (`clan/quests.py`) — 12

| Тип | Квест | Награда | Цель |
|---|---|---|---|
| daily | Болтун | 30 DC | 50 сообщений |
| daily | Голос | 50 DC | 1 час в ГЧ |
| daily | Азарт | 30 DC | 3 партии в казино |
| daily | Активный | 20 DC | 5 взаимодействий с панелями клана |
| weekly | Мега-болтун | 200 DC | 1000 сообщений |
| weekly | Марафонец | 250 DC | 10 часов в ГЧ |
| weekly | Азартная неделя | 150 DC | 30 партий в казино |
| weekly | Удачливый | 350 DC | выиграть 3000 DC в казино |
| once | Первый отзыв | 150 DC | первый отзыв в сезоне |
| once | Щедрость | 200 DC | подарить 500 DC |
| once | Джекпот | 500 DC | >10K DC за раз |
| once | Лидер клана | 400 DC | топ-1 клана |

---

<a id="cases"></a>

## ◆ 11 · 🎁 Кейсы

**5 кейсов**, призы — DC + редкие роли + бусты + скидки. Полная история в `bonus_case_opens`.

<div align="center">

<table>
<thead><tr><th>Кейс</th><th align="right">Цена</th><th>Макс. приз</th><th>Тема</th></tr></thead>
<tbody>
<tr><td><b>Попробуй удачу</b></td><td align="right">100 DC</td><td>1 400 DC</td><td>Лёгкий вход, мелкие призы</td></tr>
<tr><td><b>Быстрый куш</b></td><td align="right">300 DC</td><td>4 200 DC</td><td>Средние DC + редкий буст/роль</td></tr>
<tr><td><b>Серьёзный куш</b></td><td align="right">500 DC</td><td>7 000 DC</td><td>Бусты, скидки, крупные суммы</td></tr>
<tr><td><b>Королевский куш</b></td><td align="right">1 000 DC</td><td>14 000 DC</td><td>Роли, бусты, джекпот</td></tr>
<tr><td><b>Мифический куш</b></td><td align="right">2 000 DC</td><td><b>28 000 DC</b></td><td>Максимум азарта</td></tr>
</tbody>
</table>

</div>

Типы призов: `dc` · `role` (`days` или навсегда) · `boost` (`boost_messages_x2`, `boost_all_x2`, `boost_review_x2`) · `discount` (`5` / `7`).
Pillow-рендер анимации кейса. Также есть **акция дня** — анонс приходит в ЛС клубным.

---

<a id="buyall"></a>

## ◆ 12 · 🛒 BuyAll вне каталога

Если товара нет в `catalog/menu_*.json`, Consultant **не отказывает**:

1. Понимает запрос (например Fortnite).
2. Ищет в интернете, что продают/варианты, показывает список.
3. Просит выбрать и уточнить детали.
4. Для точной цены говорит: **дождаться продавца**, он сделает **ручной счёт**.
5. Вызывает `request_buyall_order`, отправляет продавцу в **Telegram BuyAll** + `ai_escalations` + Discord log.
6. Дальше продавец вручную выставляет счёт; оплата/чеки/выдача — обычным путём. **Выдача заказов не автоматизируется.**

---

<a id="achievements"></a>

## ◆ 13 · 🏆 Достижения и квесты

### 48 достижений · 8 категорий × 6 · суммарно 17 820 DC

<div align="center">

<table>
<thead><tr><th>Категория</th><th>Примеры</th><th align="right">Достижений</th></tr></thead>
<tbody>
<tr><td>Базовые</td><td>Новичок · Первое слово · Голос · Первый отзыв · Первая покупка · Создатель Diamond</td><td align="right">6</td></tr>
<tr><td>Покупатели</td><td>Бронза → Покупатель Века (по числу отзывов)</td><td align="right">6</td></tr>
<tr><td>Экономика</td><td>Богач · Сотня · Миллионер · Инвестор · Банкир · Щедрый</td><td align="right">6</td></tr>
<tr><td>Активность</td><td>Болтун · Спамер · Легенда чата · Голос комьюнити · Голосовой маньяк · Критик</td><td align="right">6</td></tr>
<tr><td>Кланы</td><td>Первый вклад · Тысячник · Мега-вклад · Клан-магнат · Чемпион · Верный</td><td align="right">6</td></tr>
<tr><td>Казино</td><td>Орёл или решка · Двадцать одно · Джекпот · Азартный · Казино-магнат · Хайроллер</td><td align="right">6</td></tr>
<tr><td>Квесты</td><td>Первый квест → Легенда квестов</td><td align="right">6</td></tr>
<tr><td>Персонал</td><td>Первый тикет · Менеджер · Топ-менеджер · Идеальный сервис · Первая зарплата · Годовщина</td><td align="right">6</td></tr>
</tbody>
</table>

</div>

<details>
<summary><b>Полный список из 48 достижений</b> — раскрыть</summary>

<br>

| Категория | Достижение | Награда | Условие |
|---|---|---|---|
| base | Новичок | 100 | Зайти на сервер впервые |
| base | Первое слово | 50 | Написать первое сообщение |
| base | Голос | 50 | Зайти в голосовой канал |
| base | Первый отзыв | 100 | Оставить первый отзыв |
| base | Первая покупка | 100 | Купить товар за DC |
| base | Создатель Diamond | 1000 | Основать Diamond Shop |
| buyers | Бронза | 100 | Bronze Buyer (1–5 отзывов) |
| buyers | Серебро | 200 | Silver Buyer (6–10) |
| buyers | Золото | 300 | Gold Buyer (11–15) |
| buyers | Алмаз | 500 | Diamond Buyer (16–20) |
| buyers | Кристалис | 700 | Crystalis Buyer (21–25) |
| buyers | Покупатель Века | 1000 | PKA (26+) |
| economy | Богач | 100 | 10 000 DC на балансе |
| economy | Сотня | 300 | 100 000 DC |
| economy | Миллионер | 1000 | 1 000 000 DC |
| economy | Инвестор | 150 | потратить 5 000 DC |
| economy | Банкир | 500 | потратить 100 000 DC |
| economy | Щедрый | 200 | подарить 10 000 DC |
| activity | Болтун | 100 | 1 000 сообщений |
| activity | Спамер | 300 | 10 000 сообщений |
| activity | Легенда чата | 1000 | 100 000 сообщений |
| activity | Голос комьюнити | 200 | 100 часов в ГЧ |
| activity | Голосовой маньяк | 500 | 500 часов в ГЧ |
| activity | Критик | 300 | 100 отзывов |
| clan | Первый вклад | 50 | вклад в копилку |
| clan | Тысячник | 100 | 1 000 DC вклада |
| clan | Мега-вклад | 300 | 10 000 DC вклада |
| clan | Клан-магнат | 1000 | 50 000 DC вклада |
| clan | Чемпион | 500 | выиграть сезон |
| clan | Верный | 300 | 3 сезона в клане |
| casino | Орёл или решка | 20 | сыграть в монетку |
| casino | Двадцать одно | 100 | блэкджек с двух карт |
| casino | Джекпот | 300 | MEGA-джекпот в рулетке |
| casino | Азартный | 150 | 100 партий |
| casino | Казино-магнат | 500 | 1 000 партий |
| casino | Хайроллер | 200 | ставка 10 000 DC |
| quests | Первый квест | 50 | выполнить квест |
| quests | Новичок-охотник | 100 | 10 квестов |
| quests | Квест-охотник | 300 | 50 квестов |
| quests | Мастер квестов | 500 | 100 квестов |
| quests | Гуру квестов | 800 | 200 квестов |
| quests | Легенда квестов | 1500 | 500 квестов |
| staff | Первый тикет | 100 | закрыть тикет |
| staff | Менеджер | 300 | 10 тикетов |
| staff | Топ-менеджер | 1000 | 100 тикетов |
| staff | Идеальный сервис | 200 | 10 оценок 5/5 |
| staff | Первая зарплата | 100 | первая зарплата |
| staff | Годовщина | 500 | 12 зарплат подряд |

</details>

### Квесты (глобальные) — 12
4 daily · 4 weekly · 4 once. Прогресс в `quest_progress`, награды DC. (См. таблицу клановых квестов выше для примера структуры; глобальные квесты живут в `clan/quests.py`.)

---

<a id="panels"></a>

## ◆ 14 · 🖥 Панели и команды

### Пользовательские слэш-команды — почти не нужны

| Команда | Что делает |
|---|---|
| `/say` | отправить сообщение от бота |
| `/dc_file` | выгрузить DC-данные файлом |

Всё остальное — **панели, кнопки, селекты, модалки, persistent views**.

### Панели персонала

<details>
<summary><b>Экономика Сервера (`modules/commands_staff.py` + `modules/econ_panel.py` + `modules/system_discounts.py`) — один селект, 4 пункта</b></summary>

<br>

1. **Начислить** → `GiveDcModal`
2. **Снять** → `TakeDcModal`
3. **Установить скидку** → `SetSystemDiscountModal`, ввод числа 0–100 **без `%`**
4. **Убрать скидку** → `system_discount_percent=0`

Title `Экономика Сервера`. Description `Начисление по DC-Экономике, ручные операции. Также предоставлена система глобальных скидок`. Внутри `modules/econ_panel.py` аналитические функции сохранены, но отдельная системная скидка / отдельные экон-пункты в панель не выводятся.

</details>

<details>
<summary><b>Панель персонала (`modules/commands_staff.py`)</b></summary>

<br>

- **Валюта:** начислить / снять.
- **Промокоды:** создать / удалить / список.
- **Отзывы:** пересчёт + роли / выгрузка JSON / очистка / **Каталог Автозаказа** (пересборка + очистка БД).
- **Контакты для связи**, **Подробности и акции**.
- **Автовыдача ЗП** остаётся; ручной «Кодекс / зарплата / правила тикетов» не выводится.
- **Розыгрыши**, **реклама**, **акция дня**.

</details>

<details>
<summary><b>Панель «Рабочее» (`modules/hr_bot.py`)</b></summary>

<br>

- **Подать заявку на работника** — только Селектор: направление → кандидат (выбор из участников или ручной ввод) → описание → заявка владельцу в ЛС.
- **Направления:** Адвертисер · Селектор · Ассистент · Селлерс.
- **Одобрение** выдаёт роль и ставит префикс ника: `AD |` · `SC |` · `AS |` · `SL |`.
- **Зарплаты** — Pillow-карточка: аванс 15 числа, зарплата 25 числа.
- **Мои рефералы** — только Адвертисер: персональная ссылка + статистика.

</details>

<details>
<summary><b>Тикеты и скидки (`modules/commands_tickets.py`)</b></summary>

<br>

- Кнопки: **Закрыть** · **Оплатить** · **Скидки** · **Ввести промокод**.
- Графа **«Скидка на товар»** (+ системная `X% - АКЦИЯ!`).
- Цвет эмбеда (палитра) + выбор типа тикета.
- **Реальные деньги** vs **Diamond Coins**.
- Обновление эмбеда через `pending_ticket_updates` + `process_ticket_updates_task`.
- Дожим брошенных корзин `abandoned_carts_task`.

</details>

<details>
<summary><b>Бонусы (`bonus/`) · кланы (`clan/`) · BuyAll</b></summary>

<br>

- **Бонус:** акция дня · кейсы. Ежедневный подарок — в панели профиля, рефералы — в «Рабочем».
- **Кланы:** выбор клана, копилка, квесты, достижения, панель, сезон 28 дней.
- **BuyAll:** товары вне каталога → интернет-варианты → Telegram продавцу → ручной счёт.

</details>

### Фоновые системы (`modules/systems.py` + `core/bot.py`)

- **Розыгрыши** `GiveawayView/Select/Panel`, шаблоны, отчёты, `giveaway_pending_payouts`.
- **Реклама** `active_ads`, личные каналы, очистка, `@everyone/@here/без пинга`.
- **Зарплата сотрудников** + аванс + достижения персонала.
- **Рейтинг продавцов**, кодекс магазина (PNG), `ticket_reviews`, оценки 5/5.
- **Роли покупателей** по числу отзывов (`Bronze → PKA`), реакции, `reaction_roles`.
- **Отзывы** с антиспамом + наградами + `ticket_reviews`.

### Telegram (`modules/tg_bot.py`)

Только уведомления о новых тикетах: реальные деньги, BuyAll, Diamond Coins. В сообщении — покупатель, о чём чат, детали, сумма/заказ, канал, время и ссылка на чат в Discord. Подписка на уведомления — `/start` + кодовое слово (`TG_ACCESS_CODE`), отписка — `/stop`; при пустой таблице `tg_admins` можно задать `TG_CHAT_ID`. Переменные: `TG_BOT_TOKEN`, `TG_PROXY_URL`, `TG_CHAT_ID`.

---

<a id="stack"></a>

## ◆ 15 · Стек

<div align="center">

| Слой | Технология |
|---|---|
| Язык | **Python 3** |
| Discord | **disnake ≥ 2.12.1** (`commands.Bot`, persistent views, `tasks.loop`) |
| База | **SQLite** (`sqlite3`, row factory, миграции, `ON CONFLICT`) + JSON |
| ИИ | **OpenAI-compatible** `POST /chat/completions`, `tools`, `tool_choice=auto`, temp 0.1 |
| Пулы моделей | `scripts/models.py`, `DIALOG_MODELS` / `OCR_MODELS`, fallback, карантин |
| HTTP | **aiohttp**, **requests** |
| Рендер | **Pillow** (профили, счета, кейсы, панели, баннеры), шрифты `add/` |
| Документы | **PyMuPDF (`fitz`)** — PDF чеки → JPEG |
| OCR | vision-модели (`OCR_MODELS`), base64 JPEG ≤1600px |
| Telegram | `aiohttp`-клиент, proxy, `tg_admins` |
| Аналитика | самодостаточный **HTML** (`shop_analytics.py`, CSS+SVG, без CDN/JS) |
| Точка входа | `asyncio`, `asyncio.gather`, `logging` |

</div>

---

<a id="start"></a>

## ◆ 16 · Быстрый старт

### Требования

- **Python 3** (современная 3.x)
- Discord-бот-токен + права на сообщения / управление тикетами / роли
- (опц.) второй токен для **Consultant**
- (опц.) OpenAI-compatible **API-ключ** + **base URL**
- (для PDF-чеков) `PyMuPDF`

### Установка

```bash
git clone https://github.com/starbowteam/diamond-bot.git
cd diamond-bot

python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate

pip install -r requirements.txt
```

### Конфигурация `.env` (в корне, **вне git**)

```env
# ─── Основной бот ─────────────────────────────
BOT_TOKEN=

# ─── Consultant (опционально; нужны оба + DIAMOND_API) ───
AI_MANAGER_TOKEN=
DIAMOND_API=
AI_MANAGER_BASE_URL=https://api.zveno.ai/v1

# ─── HR-бот «Рабочее» (опционально) ───────────
HHRU_TOKEN=

# пулы моделей (comma-separated; пусто = дефолт из scripts/models.py)
DIALOG_MODELS=deepseek/deepseek-v4.1-flash-1017
OCR_MODELS=google/gemini-3-flash-preview
# VISION_MODELS=         # legacy
# RECEIPT_VISION_MODEL=  # legacy

# ─── Telegram (опционально) ───────────────────
TG_BOT_TOKEN=
TG_PROXY_URL=

# ─── Аналитика ────────────────────────────────
SHOP_ANALYTICS_DB=         # путь к SQLite; по умолчанию data/diamond.db
```

> **Никогда не коммитьте `.env`, токены, API-ключи и приватные данные.** В README только **имена** переменных.

### Запуск

```bash
python main.py
```

```text
📦 Каталог Автозаказа: 28 товаров
⏳ Запуск основного бота...
⏳ Запуск Consultant...        # если заданы AI_MANAGER_TOKEN + DIAMOND_API
⏳ Запуск HR-бота...           # если задан HHRU_TOKEN
⏳ Запуск notify-ботов...      # Достижения / Розыгрыши / Клановая / Экономика (если заданы токены)
✅ Все боты отправлены на подключение. Ожидание событий...
```

или `bash run.sh`. Остановка — <kbd>Ctrl</kbd> + <kbd>C</kbd>.

---

<a id="config"></a>

## ◆ 17 · Конфигурация

### Переменные окружения

<div align="center">

| Переменная | Обяз. | По умолчанию | Назначение |
|---|---|---|---|
| `BOT_TOKEN` | ✅ | — | токен основного Discord-бота |
| `AI_MANAGER_TOKEN` | ▫️ | — | токен второго бота (Consultant) |
| `HHRU_TOKEN` | ▫️ | — | токен HR-бота «Рабочее» (заявки на работников) |
| `DIAMOND_API` | ▫️ | — | ключ LLM (OpenAI-compatible API) |
| `AI_MANAGER_API_KEY` | ▫️ | — | старое имя ключа LLM, поддерживается |
| `AI_MANAGER_BASE_URL` | ▫️ | `https://api.zveno.ai/v1` | base URL `…/v1` |
| `DIALOG_MODELS` | ▫️ | `deepseek/deepseek-v4.1-flash-1017` | пул диалога, comma-separated |
| `OCR_MODELS` | ▫️ | `google/gemini-3-flash-preview` | пул чтения чеков |
| `VISION_MODELS` | ▫️ | = `OCR_MODELS` | legacy-имя |
| `RECEIPT_VISION_MODEL` | ▫️ | = `OCR_MODELS` | legacy-имя |
| `TG_BOT_TOKEN` | ▫️ | — | токен Telegram-бота |
| `TG_PROXY_URL` | ▫️ | — | прокси для Telegram |
| `SHOP_ANALYTICS_DB` | ▫️ | `data/diamond.db` | БД для аналитики |
| `NOTIFY_ACHIEVEMENTS_TOKEN` | ▫️ | — | DM-бот уведомлений: достижения/активность/квесты |
| `NOTIFY_GIVEAWAYS_TOKEN` | ▫️ | — | DM-бот уведомлений: розыгрыши |
| `NOTIFY_CLAN_TOKEN` | ▫️ | — | DM-бот уведомлений: клан/сезон/выплаты |
| `NOTIFY_ECONOMY_TOKEN` | ▫️ | — | DM-бот уведомлений: экономика/акции/подарки/заказы |
| `NOTIFY_*_ENABLED` | ▫️ | `1` | включение каждого notify-бота |
| `NOTIFY_DB_PATH` | ▫️ | `data/notify_bot.db` | очередь/дедуп/аудит уведомлений |
| `PANEL_CLEANUP_ON_START` | ▫️ | `1` | при старте очищать каналы панелей (все сообщения) |

</div>

**Внутренняя конфигурация** (`core/utils.py:CONFIG`, не env): `GUILD_ID`, каналы логов/тикетов/платных,
`TICKET_CATEGORY_ID`, `PAID_CATEGORY_ID`, `COINS_CATEGORY_ID`, `TICKET_COOLDOWN_SECONDS`,
`ROLE_IDS`, `ADMIN_*`, `REVIEW_MODERATION_ROLES`, `TICKET_*_ROLES`, `MANAGER_ROLE_ID`, `SELLER_ROLE`,
`MAX_DAILY_MESSAGES`, `SHOP_CATALOG_PATH`, `EMBED_IMAGE_URL`, шаблоны. **Секреты в `CONFIG` не кладём.**

**Системные настройки** (SQLite `settings`): `system_discount_percent`, прочее; `promo_codes`; `autoorder_catalog`.

### База данных

`data/diamond.db`, схема создаётся `CREATE TABLE IF NOT EXISTS` + миграции `ALTER TABLE`.
Основные таблицы: `dc_cache`, `user_items`, `promo_codes`, `ticket_owners`, `ticket_managers`, `manager_stats`,
`closed_orders`, `ticket_reviews`, `ticket_cooldowns`, `clans`, `clan_members`, `clan_cycle`, `clan_contributions`,
`clan_payouts`, `clan_achievements`, `quests`, `quest_progress`, `clan_daily_limit`,
`bonus_case_opens`, `invites`, `invites_snapshot`, `user_ref_links`, `reaction_roles`, `settings`, `autoorder_catalog`, `daily_gift_streaks`,
`ai_manager_sessions`, `ai_manager_history`, `ai_manager_user_prefs`, `pending_ticket_updates`, `ai_escalations`,
`active_ads`, `giveaways`, `giveaway_pending_payouts`, `tg_admins`.
**JSON-кэши** рядом в `data/`.

---

<a id="deploy"></a>

## ◆ 18 · Деплой

- Приложение **stateless кроме `data/`** + `catalog/`. **Сохраняйте том `/app/data`** (на Bothost — `/app/data` переживает пересборку; репозиторный `data/diamond.db` — лишь снимок).
- Запуск **одной** командой `python main.py`.
- Переменные окружения — секреты платформы, **не в репозитории**.
- При старте: `fix_stripe` (автозамена ссылок), `core.catalog.auto_init`, `setup_commands_staff`.
- Регистрируются persistent views (тикеты, панели, `DCView`, кейсы, кланы, бонусы…).
- Совместимо с **Bothost** (сборка репозитория, ветка `main`), любым VPS/Docker. Пример:

```bash
# как команда старта
python main.py
```

---

<a id="tests"></a>

## ◆ 19 · Тесты и качество

```bash
# синтаксис
python -m py_compile main.py core/*.py modules/*.py clan/*.py bonus/*.py

# чеки, чаевые, допуск ±1 ₽ (21/21 в текущей версии)
python scripts/test_receipt_tips.py

# конфигурация моделей (офлайн, без ключа)
python scripts/test_model_config.py
python scripts/test_model_fallback.py
python scripts/test_models.py --check-config

# какие модели живые
python scripts/list_provider_models.py --probe --write-env

# полный прогон моделей (диалог · tools · vision)
python scripts/test_models.py
python scripts/test_models.py --pool dialog
python scripts/test_models.py --pool ocr --tests vision

# HTML-аналитика магазина
python scripts/shop_analytics.py --demo --open
python scripts/shop_analytics.py --months 6 --out report.html
```

| Тест-скрипт | Проверяет |
|---|---|
| `scripts/test_receipt_tips.py` | разбор суммы, `ok/ok_tip/amount_mismatch`, ±1 ₽, чаевые, PDF/картинки |
| `scripts/test_model_config.py` | весь каталог в диалоге, OCR отдельно, `create_invoice`-схема |
| `scripts/test_model_fallback.py` | 404 → следующая модель, карантин 6 ч |
| `scripts/test_models.py` | `chat` · `tools` · `vision`, отчёт `scripts/model_report.{json,md}` |
| `scripts/shop_analytics.py` | выручка, чеки, клиенты, heatmap, цены → HTML |

Подробнее — [`scripts/README.md`](scripts/README.md).

---

<a id="security"></a>

## ◆ 20 · Безопасность

<table>
<tr><td width="50%" valign="top">

<b>Секреты</b>
- Только <code>.env</code> / секреты платформы; <b>не коммитить</b>.
- В README — <b>имена</b> переменных, не значения.
- Не логировать токены/ключи/пароли.
- Промокоды — отдельно (<code>promo_codes</code>, <code>data/promo_codes.txt</code>).
- TG-код доступа — <b>вне репозитория</b>.

</td>
<td width="50%" valign="top">

<b>Данные & доступ</b>
- SQLite-файл хранит балансы/заказы — <b>регулярный бэкап <code>data/diamond.db</code></b>.
- Прод-данные живут в томе <code>/app/data</code>, не в git-снимке.
- Проверка цены из <b>каталога</b>, а не из сообщения клиента.
- Анти-абьюз, кулдауны, авто-закрытие тикета.
- Эскалация спорных оплат продавцу; логи <code>log_discord</code>.

</td>
</tr>
</table>

---

<a id="faq"></a>

## ◆ 21 · FAQ

<details>
<summary><b>Это два отдельных бота?</b></summary>
<br>Нет. Один процесс, три <code>commands.Bot</code>, <code>asyncio.gather</code>. Нужны три токена: <code>BOT_TOKEN</code>, опционально <code>AI_MANAGER_TOKEN</code> + <code>DIAMOND_API</code> для Consultant и опционально <code>HHRU_TOKEN</code> для HR-бота «Рабочее».
</details>

<details>
<summary><b>Откуда ИИ берёт цены?</b></summary>
<br>Только из <code>catalog/menu_*.json</code>. Придуманные клиентом цифры игнорируются. «Цена обсуждается» / нет в каталоге → <code>escalate_to_human</code>. Скидка накладывается ботом.
</details>

<details>
<summary><b>Как работает системная скидка?</b></summary>
<br><code>settings.system_discount_percent</code>, панель «Системные скидки». Одна цифра на все тикеты. Поле ровно <code>X% - АКЦИЯ!</code>. <code>discount = max(тикет, системная)</code>. Системная — минимум. ИИ сразу называет цену со скидкой. Пункт экон-панели <b>11</b>.
</details>

<details>
<summary><b>Что если клиент передумал / прислал другой чек?</b></summary>
<br>Новый <code>create_invoice</code> → старый счёт гасится, история сохраняется, присланный чек учитывается. Недоплата отклоняется; переплата → чаевые; допуск ±1 ₽.
</details>

<details>
<summary><b>Где хранятся данные?</b></summary>
<br>SQLite <code>data/diamond.db</code> + JSON-каталоги + JSON-кэши. Схема создаётся автоматически + миграции.
</details>

<details>
<summary><b>Как добавить товар?</b></summary>
<br>Для витрины — поле в <code>catalog/menu_*.json</code> (<code>name</code> + цена). Для автозаказа — <code>data/autoorder_catalog.json</code> + пересборка из панели. Для DC-Shop — <code>catalog/shop_catalog.json</code>. ИИ подхватит после перезагрузки/пересборки.
</details>

<details>
<summary><b>Какие модели поддерживаются?</b></summary>
<br>Любой OpenAI-compatible провайдер через <code>AI_MANAGER_BASE_URL</code> + <code>DIAMOND_API</code>. Пулы — <code>DIALOG_MODELS</code>/<code>OCR_MODELS</code>, фолбэк, карантин. См. <code>scripts/README.md</code>.
</details>

---

<a id="license"></a>

## ◆ 22 · Лицензия

Отдельный файл лицензии в репозитории **не добавлен**. Перед публичным распространением уточните права у правообладателя.
Код и каталоги предоставлены «как есть»; **секреты и данные сервера не входят в поставку**.

---

<a id="changelog"></a>

## ◆ 23 · Последние изменения

- **`28898de`** — «Polish system discounts panel, field format, AI price quotes».
- **`297e05f`** — «Do not cap system discount below 90 in AI invoices».
- **`edebdb6`** — «Add global system discounts panel and AI-manager cart/change/follow-up».
- Системные скидки: `settings.system_discount_percent`, `modules/system_discounts.py`, панель `X% - АКЦИЯ!`, приоритет `max`, `final ≤ max(90, discount)`, ИИ цена со скидкой, пункт `11`.
- Consultant: корзина, смена счёта, дожим 15 мин → 2 ч → сутки, ±1 ₽, чаевые, OCR-пул.

---

<div align="center">

<img src="docs/assets/divider.svg" alt="" width="70%">

<p><sub>Diamond Shop · diamond-bot · сделано с <b>◆</b> · <a href="#top">наверх ↑</a></sub></p>

</div>
