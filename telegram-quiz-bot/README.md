# Telegram Quiz Bot — документація

Асинхронний Telegram-бот для проходження тестів з **маркетингових комунікацій**. Підтримує звичайні тести, адмін-панель, класи учнів, груповий розклад, аналітику та Giphy-анімації.

---

## Швидкий старт

### 1. Вимоги

- **Python 3.10+** (рекомендовано 3.12)
- **Linux / macOS / WSL** (скрипт `run.sh` — bash)
- Токен бота від [@BotFather](https://t.me/BotFather)
- Ваш Telegram `chat_id` (наприклад, через [@userinfobot](https://t.me/userinfobot))

### 2. Встановлення

```bash
cd telegram-quiz-bot
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

### 3. Налаштування `.env`

Відредагуйте `.env`:

```env
TELEGRAM_BOT_TOKEN=123456:ABC-DEF...          # обов'язково
SUPERADMIN_CHAT_IDS=123456789                 # ваш chat_id (кілька — через кому)
GIPHY_API_KEY=                                # необов'язково
GIPHY_MAX_PER_USER_HOUR=5
GIPHY_MAX_GLOBAL_HOUR=50
GIPHY_SEND_ON=finish,sometimes
TIMEZONE=Europe/Kyiv
```

| Змінна | Опис |
|--------|------|
| `TELEGRAM_BOT_TOKEN` | Токен бота. Без нього запуск неможливий. |
| `SUPERADMIN_CHAT_IDS` | Chat ID головного адміна. Має доступ до `/admin` і керування іншими адмінами. |
| `GIPHY_API_KEY` | Ключ [Giphy API](https://developers.giphy.com/). Якщо порожній — GIF не надсилаються. |
| `GIPHY_SEND_ON` | Коли слати GIF: `finish` (на завершення), `sometimes` (рідко при правильній відповіді). |
| `TIMEZONE` | Часовий пояс для планування групових тестів (за замовчуванням `Europe/Kyiv`). |

### 4. Запуск

```bash
./run.sh
```

Скрипт `run.sh` автоматично:
- створить `.venv`, якщо його немає;
- встановить залежності;
- перевірить наявність `.env`;
- запустить `main.py`.

Альтернатива вручну:

```bash
.venv/bin/python main.py
```

У консолі з'явиться `Bot started`. Після цього відкрийте бота в Telegram і надішліть `/start`.

### 5. Перевірка роботи

```bash
.venv/bin/python test_smoke.py
```

Smoke-тести перевіряють завантаження YAML, логіку тестів, БД, ролі, планувальник і сповіщення адміну — **без підключення до Telegram**.

### 6. Важливі правила запуску

| Правило | Чому |
|---------|------|
| **Лише один екземпляр бота** | Два процеси → `TelegramConflictError`. |
| **Бот має працювати під час заняття** | Групові тести запускаються фоновим планувальником у процесі бота. |
| **Не комітьте `.env` і `data/quiz_bot.db`** | Секрети та дані учнів — локально (див. `.gitignore`). |
| **Запускайте через venv** | `python3 main.py` без venv → `ModuleNotFoundError: aiogram`. |

---

## Користувацький посібник

### Для учнів (student)

1. Надішліть боту **`/start`** — реєстрація в системі.
2. **`/choose_test`** або кнопка «Обрати тест» — список доступних тестів.
3. Відповідайте **inline-кнопками** (A, B, C, D).
4. **`/results`** — історія ваших результатів.

**Груповий тест:** коли адмін запланував сесію, учень отримує повідомлення з кнопкою «Почати тест». Поки тест активний, `/choose_test` показує саме його.

### Для адміністраторів (admin)

Команда **`/admin`** відкриває панель:

| Розділ | Що робить |
|--------|-----------|
| **Створити тест** | Покроковий майстер (FSM) у чаті |
| **Керування тестами** | Перегляд, редагування питань і ліміту часу |
| **Мої класи** | Створення класів, додавання/видалення учнів за `@username` |
| **Запланувати тест** | Клас + тест + дата/час (у `TIMEZONE`) |
| **Аналітика** | Користувачі, середні бали, статистика по класах |

**Скасування будь-якого процесу:** `/cancel`, текст «скасувати» або кнопка «Скасувати».

### Для superadmin

Superadmin задається в `.env` (`SUPERADMIN_CHAT_IDS`). Додатково:

- призначення та зняття ролі `admin` за `@username`;
- перегляд усіх класів (не лише своїх);
- повний доступ до аналітики.

### Типовий сценарій заняття

```
1. Superadmin → /admin → «Мої класи» → створити клас
2. Додати учнів (@username) — учні мають бути з /start
3. /admin → «Запланувати тест» → клас, тест, дата/час
4. Бот працює в фоні → учні отримують сповіщення в запланований час
5. Після завершення → адмін отримує звіт з результатами в Telegram
```

---

## Можливості системи

### Тести

- Тести зберігаються у **YAML** (`data/*.yaml`) і синхронізуються з SQLite при старті.
- У комплекті 2 повні тести по 22 питання + можливість створювати нові через майстер.
- **Майстер:** мінімум **1 питання** для збереження; для лабораторної рекомендовано **20+**.
- Питання **перемішуються**; варіанти відповідей — теж.
- Результат: `(правильні / усі питання) × 100%`. Невідповідені питання знижують бал.

### Групові (заплановані) тести

- Адмін обирає клас, тест, дату й час.
- У запланований момент бот надсилає учням класу кнопку «Почати».
- Ліміт часу рахується **для всієї сесії** (від моменту активації), а не від натискання кожним учнем.
- Коли час спливає — активні сесії **автозавершуються**, результати зберігаються.
- Якщо **всі учні здали раніше** — сесія закривається достроково.
- **Адмін, який запланував тест**, отримує звіт: хто здав, бали, хто не здав.

### Giphy

- GIF на **завершення** тесту (різні запити залежно від балу).
- Іноді GIF при **правильній** відповіді (кожна 5-та правильна, якщо увімкнено `sometimes`).
- **Rate limit:** не більше N GIF на користувача та глобально за годину.

### Аналітика

- Загальна кількість користувачів, активність за 7/30 днів.
- Середній бал по кожному тесту.
- Топ-5 результатів.
- Статистика по класах і групових сесіях.

---

## Архітектура

### Стек технологій

| Компонент | Технологія |
|-----------|------------|
| Telegram API | [aiogram 3](https://docs.aiogram.dev/) |
| Асинхронність | `asyncio`, `async`/`await` |
| База даних | SQLite через [aiosqlite](https://github.com/omnilib/aiosqlite) |
| Конфігурація тестів | YAML ([PyYAML](https://pyyaml.org/)) |
| HTTP (Giphy) | [aiohttp](https://docs.aiohttp.org/) |
| Часові пояси | [pytz](https://pythonhosted.org/pytz/) |
| Змінні середовища | [python-dotenv](https://github.com/theskumar/python-dotenv) |
| FSM (майстри адміна) | aiogram FSM + `MemoryStorage` |

### Структура проєкту

```
telegram-quiz-bot/
├── main.py                 # Точка входу: ініціалізація, роутери, polling, scheduler
├── config.py               # Шляхи, змінні з .env
├── run.sh                  # Скрипт запуску
├── test_smoke.py           # Локальні smoke-тести (без Telegram)
├── requirements.txt
├── .env.example
├── .gitignore
│
├── bot/
│   ├── bot_manager.py      # BotManager: сесії, старт/кінець тесту, відповіді
│   ├── middleware.py       # Ін'єкція bot_manager, auth, giphy в handlers
│   ├── keyboards.py        # Inline-клавіатури
│   ├── handlers/
│   │   ├── commands.py     # /start, /choose_test, /results
│   │   ├── callbacks.py    # Кнопки меню, відповіді, групові тести
│   │   ├── fsm_cancel.py  # /cancel, скасування FSM
│   │   ├── admin.py        # /admin, аналітика, керування адмінами
│   │   ├── admin_wizard.py # Майстер створення тесту
│   │   ├── admin_tests.py  # Перегляд і редагування тестів
│   │   ├── admin_classes.py# CRUD класів і учнів
│   │   └── admin_schedule.py # Планування групових тестів
│   ├── services/
│   │   ├── auth.py         # Ролі admin / superadmin
│   │   ├── scheduler.py    # Фоновий цикл: старт, завершення, звіт адміну
│   │   ├── analytics.py    # Звіти для /admin
│   │   ├── giphy.py        # GIF з rate limit
│   │   └── test_storage.py # Збереження YAML + sync з БД
│   └── states/
│       └── admin_states.py # FSM-стани майстрів
│
├── models/                 # Доменна логіка (без Telegram)
│   ├── item.py             # Одне питання (Item)
│   ├── item_collection.py  # Колекція питань (ItemCollection), завантаження YAML
│   ├── engine.py           # Engine: проходження тесту
│   ├── statistics.py       # Statistics: підрахунок балів
│   └── test_validator.py   # Валідація структури тесту
│
├── database/
│   ├── schema.sql          # DDL таблиць
│   ├── db.py               # Database: async CRUD
│   └── migrate.py          # Міграції для існуючих БД
│
└── data/
    ├── *.yaml              # Файли тестів
    └── quiz_bot.db         # SQLite (створюється автоматично, в .gitignore)
```

### Потік даних (загальна схема)

```
Telegram → aiogram Dispatcher → handlers → BotManager → Engine / Statistics
                                              ↓
                                         Database (SQLite)
                                              ↓
                                         data/*.yaml
```

### Потік проходження тесту

```
/start → /choose_test → inline-кнопка тесту
    → BotManager.begin_test()
        → ItemCollection.load_yaml() + shuffle
        → Engine.start_test()
    → питання + answer_keyboard
    → callback answer: → BotManager.process_answer()
        → Engine.record_answer() + Statistics.record_answer()
    → наступне питання або end_test() → insert_result()
```

### Планувальник (scheduler)

Фонова задача `scheduler_loop()` запускається в `main.py` і працює кожні **30 секунд**:

```
scheduler_loop (кожні 30 с)
    │
    ├─ fetch_due_scheduled_tests()
    │     └─ activate_scheduled_test() → сповіщення учням класу
    │
    ├─ complete_expired_sessions()
    │     ├─ примусове end_test() для активних сесій
    │     └─ finish_scheduled_test() → звіт адміну
    │
    └─ complete_early_finished_tests()
          └─ якщо всі учні здали → finish_scheduled_test()
```

---

## База даних

Файл: `data/quiz_bot.db` (SQLite). Створюється при першому запуску.

| Таблиця | Призначення |
|---------|-------------|
| `users` | Telegram chat_id, username |
| `tests` | Назва тесту, ліміт часу (секунди) |
| `admins` | Ролі admin / superadmin |
| `classes` | Навчальні класи |
| `class_members` | Зв'язок учень ↔ клас |
| `scheduled_tests` | Заплановані групові сесії (status: pending → active → completed) |
| `results` | Результати учнів (`scheduled_test_id` для групових) |

Міграції: `database/migrate.py` — додає нові таблиці/колонки до існуючої БД без втрати даних.

---

## Формат YAML-тесту

```yaml
test_name: "Маркетингові комунікації"
time_limit: 900          # секунди (900 = 15 хвилин)
questions:
  - id: 1
    question: "Текст питання?"
    options: ["Варіант A", "Варіант B", "Варіант C", "Варіант D"]
    answer: 2              # індекс правильної відповіді (0-based)
  - id: 2
    question: "..."
    options: ["...", "...", "...", "..."]
    answer: 0
```

**Правила:**
- `id` — унікальний у межах тесту.
- `answer` — індекс у масиві `options` (0 = перший варіант).
- `time_limit` — у секундах; для групових тестів це **жорсткий дедлайн сесії**.

---

## Ролі та права доступу

| Роль | Як отримати | Права |
|------|-------------|-------|
| **student** | `/start` | Проходити тести, `/results` |
| **admin** | Superadmin призначає через `/admin` | Усе student + `/admin`, класи, тести, розклад, аналітика |
| **superadmin** | `SUPERADMIN_CHAT_IDS` у `.env` | Усе admin + керування адмінами, усі класи |

---

## Розробка та Git

### Додати тест вручну (без майстра)

1. Створіть `data/my_test.yaml` за форматом вище.
2. Перезапустіть бота — `sync_tests_from_yaml()` підхопить файл.

### Git

```bash
git init
git add .
git commit -m "Telegram quiz bot"
```

**Не комітьте:** `.env`, `.venv/`, `data/quiz_bot.db`, `__pycache__/`.

---

## FAQ — відповіді на типові питання

### Чи є в проєкті асинхронність?

**Так.** Проєкт повністю асинхронний на базі `asyncio`.

| Де | Що асинхронне |
|----|----------------|
| `main.py` | `asyncio.run(main())`, `dp.start_polling()`, `asyncio.create_task(scheduler_loop)` |
| `bot/handlers/*.py` | Усі обробники — `async def` |
| `database/db.py` | Усі запити до SQLite через **aiosqlite** (`async with`, `await db.execute`) |
| `bot/services/scheduler.py` | Фоновий цикл `scheduler_loop()` з `await asyncio.sleep(30)` |
| `bot/services/giphy.py` | HTTP-запити до Giphy через **aiohttp** |
| `bot/bot_manager.py` | `UserSession.lock` — `asyncio.Lock` для безпеки паралельних відповідей |

**Синхронна** лише доменна логіка в `models/` (`Engine`, `Statistics`, `Item`) — вона швидка і не блокує event loop.

---

### Як працюють сесії користувачів?

`BotManager` зберігає активні сесії в пам'яті:

```python
self.sessions: dict[int, UserSession]  # chat_id → сесія
```

Кожна `UserSession` містить `Engine`, `Statistics`, перемішані питання та `asyncio.Lock`. Сесії **не зберігаються на диск** — при перезапуску бота незавершені тести губляться (результати в БД лишаються лише для завершених).

---

### Чому потрібен лише один екземпляр бота?

Telegram Bot API дозволяє **одному** процесу отримувати оновлення (long polling). Другий процес з тим самим токеном викличе:

```
TelegramConflictError: terminated by other getUpdates request
```

---

### Чи працює ліміт часу для звичайних тестів (`/choose_test`)?

**Ні, автоматично — ні.** `time_limit` показується учню в тексті, але бот **не перериває** вільний тест по таймеру. Автоматичне завершення по часу працює **лише для групових (запланованих) тестів** через `scheduler.py`.

---

### Як працюють заплановані тести?

1. Адмін планує через `/admin` → дата/час у `TIMEZONE` (Kyiv).
2. Час зберігається в UTC у БД.
3. Планувальник кожні ~30 с перевіряє `pending` записи.
4. У запланований час — статус `active`, учням класу надсилається кнопка.
5. Учень **сам натискає** «Почати» — тест не стартує автоматично.
6. Після закінчення `time_limit` (або коли всі здали) — статус `completed`.

**Затримка старту:** до ~30 секунд (інтервал планувальника).

**Якщо бот був вимкнений:** при перезапуску пропущені `pending`-тести активуються одразу.

**Бот має працювати** безперервно під час заняття — планувальник не окремий cron, а частина процесу `main.py`.

---

### Чи отримує адмін результати після групового тесту?

**Так.** Адмін, який натиснув «Підтвердити» при плануванні (`created_by`), отримує повідомлення:

- скільки учнів здало;
- середній бал;
- список результатів (@username — %);
- список тих, хто **не здав**.

Додатково — `/admin` → «Аналітика» для зведеної статистики.

---

### Чому учня не вдається додати до класу?

Найчастіші причини:

1. Учень **не натиснув `/start`** — бот не знає його `chat_id`.
2. Невірний `@username` (учень змінив username або його немає).
3. Username вводять **без `@`** — бот очікує формат `@student_name`.

---

### Що таке FSM і де використовується?

**FSM (Finite State Machine)** — покрокові «майстри» в чаті aiogram.

Використовується для:
- створення тесту (`TestWizardStates`);
- редагування тестів (`TestEditStates`);
- класів (`ClassStates`);
- розкладу (`ScheduleStates`);
- керування адмінами (`AdminManageStates`).

Скасування: `/cancel`, «скасувати», кнопка «Скасувати», перехід у `/admin` або «Головне меню».

FSM-стан зберігається в **`MemoryStorage`** — при перезапуску бота незавершені майстри скидаються.

---

### Де зберігаються тести — YAML чи БД?

**Обидва:**

- **YAML** (`data/*.yaml`) — джерело правди для питань і варіантів.
- **SQLite** (`tests`, `results`) — метадані, результати, розклад, класи.

При старті: `sync_tests_from_yaml()` читає YAML → оновлює таблицю `tests`.  
Майстер/редагування: зміни пишуться в YAML **і** в БД через `test_storage.py`.

---

### Як рахується відсоток?

```
відсоток = (кількість правильних / загальна кількість питань) × 100
```

Невідповідені питання (наприклад, при автозавершенні) **знижують** бал, бо вони враховуються як неправильні.

---

### Що робить `test_smoke.py`?

Локальні тести **без Telegram API**:

- завантаження YAML;
- перемішування варіантів;
- повний цикл Engine;
- rate limit Giphy;
- БД, ролі, груповий тест;
- прострочення сесії та сповіщення адміна.

Запуск: `.venv/bin/python test_smoke.py` → `All smoke tests passed.`

---

### Як дізнатися свій `chat_id` для `.env`?

1. Напишіть [@userinfobot](https://t.me/userinfobot) — він покаже ваш Id.
2. Або надішліть `/start` своєму боту і подивіться лог (якщо додати логування).

У `.env` вказуйте саме **числовий chat_id**, не username.

---

### Чи можна запустити бота на сервері 24/7?

**Так, це рекомендовано** для групових тестів. Варіанти:

- **systemd**-сервіс на Linux VPS;
- `screen` / `tmux` на сервері;
- хостинг з постійним Python-процесом.

Приклад systemd (скорочено):

```ini
[Unit]
Description=Telegram Quiz Bot
After=network.target

[Service]
Type=simple
WorkingDirectory=/path/to/telegram-quiz-bot
ExecStart=/path/to/telegram-quiz-bot/.venv/bin/python main.py
Restart=always

[Install]
WantedBy=multi-user.target
```

---

### Помилка `ModuleNotFoundError: No module named 'aiogram'`

Ви запустили Python **без віртуального середовища**. Використовуйте:

```bash
./run.sh
# або
source .venv/bin/activate && pip install -r requirements.txt && python main.py
```

---

### Помилка `TelegramConflictError`

Запущено **два екземпляри** бота. Зупиніть зайвий процес:

```bash
pkill -f "python main.py"
# або знайдіть PID через ps aux | grep main.py
```

---

### Giphy не надсилає GIF

Перевірте:

1. `GIPHY_API_KEY` у `.env` не порожній.
2. `GIPHY_SEND_ON` містить `finish` і/або `sometimes`.
3. Не перевищено rate limit (`GIPHY_MAX_PER_USER_HOUR`, `GIPHY_MAX_GLOBAL_HOUR`).

Без ключа бот працює нормально — просто без анімацій.

---

### Які класи з лабораторної роботи реалізовані?

| Клас | Файл | Призначення |
|------|------|-------------|
| `Item` | `models/item.py` | Одне питання з варіантами |
| `ItemCollection` | `models/item_collection.py` | Набір питань, YAML |
| `Engine` | `models/engine.py` | Логіка проходження |
| `Statistics` | `models/statistics.py` | Підрахунок результатів |
| `BotManager` | `bot/bot_manager.py` | Зв'язок Telegram ↔ доменна логіка |

---

## Ліцензія та контекст

Проєкт створено для навчальної дисципліни **«Маркетингові комунікації в інформаційному суспільстві»**.

Якщо виникли питання, яких немає у FAQ — перевірте логи бота в консолі (`logging` рівня INFO) або запустіть `test_smoke.py` для ізоляції проблеми від Telegram.
