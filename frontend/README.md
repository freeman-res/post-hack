# Почта.Энерго: frontend

Веб-интерфейс сервиса управления энергоэффективностью и эксплуатацией отделений. Документ для разработчика, который принимает frontend: как запустить, как устроен код, что готово, что осталось.

Стек: React 18, TypeScript, Vite, Ant Design 5, React Router 6, TanStack Query 5, Axios, Recharts, dayjs.
Внешние CDN и шрифты не используются: всё работает без доступа к зарубежным сервисам.

## 1. Быстрый старт

Нужен Node.js 18 или новее (`node -v`).

```bat
cd frontend
copy .env.example .env
npm install
npm run dev
```

В PowerShell или bash вместо `copy` используйте `cp .env.example .env`.
Интерфейс открывается на `http://127.0.0.1:5173`. Сборка: `npm run build` (проверяет типы и собирает `dist/`).

### Запуск вместе с backend

1. Поднимите backend (см. `LOCAL_RUN.md` в корне репозитория), по умолчанию `http://127.0.0.1:8000`. Проверка: `http://127.0.0.1:8000/health` и `/docs`.
2. В `frontend/.env` должно быть `VITE_PROXY_TARGET=http://127.0.0.1:8000` и все флаги `VITE_MOCK_*=false`.
3. Перезапустите `npm run dev` (переменные `.env` читаются при старте).

Vite проксирует `/api/*` и `/uploads/*` (фото отделений) на backend. Адрес backend нигде не прописан в коде, только в `.env` (`VITE_PROXY_TARGET`) и в `nginx.conf` для Docker.

### Демо-аккаунты

Пароль для всех демо-пользователей: `password123`. Логин это email.

| Роль | Email (скрипт `scripts/seed.py`) |
| --- | --- |
| admin | `admin@post.ru` |
| regional_manager | `manager@post.ru` |
| branch_head | `head@post.ru` |
| employee | `employee@post.ru` |
| maintenance | `maintenance@post.ru` |

Если база загружена генератором (`python -m data.generate_data --load`), пользователи называются `demo<N>@post.ru`. Актуальный список смотрите на странице «Пользователи» под администратором или в таблице `users`.

## 2. Режим моков

Каждый модуль переключается отдельно флагом в `.env`: `true` берёт данные из `src/api/mock*.ts`, `false` обращается к backend.

| Флаг | Что покрывает |
| --- | --- |
| `VITE_MOCK_AUTH` | вход, `/auth/me`, пользователи |
| `VITE_MOCK_BRANCHES` | отделения, регионы, фото, экспорт |
| `VITE_MOCK_ANALYTICS` | дашборд, аналитика, рекомендации |
| `VITE_MOCK_RESOURCES` | счётчики, показания, тарифы, посещаемость, импорт |
| `VITE_MOCK_MAINTENANCE` | работы, справочники, пользовательские поля |
| `VITE_MOCK_AGENT` | ИИ-помощник |

Для приёмки все флаги должны быть `false`. В режиме моков на странице входа есть кнопки быстрого входа под каждой ролью.

## 3. Структура проекта

```
src/
  api/          axios-клиент (client.ts), типы (types.ts), сервисы по модулям, моки
  auth/         AuthContext, ScopeContext (регион и отделение в верхней панели), guards, роли, права
  components/   общие компоненты: PageHeader, QueryState (загрузка, ошибка, пусто), confirm
  layouts/      MainLayout: боковое меню по ролям и верхняя панель
  features/     модули по доменам
    analytics/    фильтры, сравнение, потребление, аномалии, рекомендации
    branches/     форма отделения, динамические поля, экспорт, справочники для списков
    maintenance/  список работ (временный, см. раздел 7)
    resources/    счётчики, показания, тарифы, посещаемость, импорт
  pages/        страницы-контейнеры (в том числе AssistantPage: ИИ-помощник)
  routes.tsx    единый список страниц: из него строятся маршруты и меню
  utils/        форматирование (ru-RU), скачивание файлов
```

### Как добавить страницу

В `src/routes.tsx` добавьте элемент в массив `appRoutes`: путь, подпись, иконка, список ролей и компонент. Маршрут, пункт бокового меню и проверка роли появятся автоматически.

### Как добавить запрос к API

1. Опишите типы в `src/api/types.ts`.
2. Добавьте функцию в сервис модуля (`src/api/*.ts`) через `http` из `client.ts`. Токен подставляется автоматически, 401 выводит из системы, 403 показывает сообщение.
3. Если нужен мок, положите данные в `src/api/mock*.ts` и ветвитесь по `isMock('модуль')`.
4. В компоненте используйте `useQuery` / `useMutation` и `QueryState` для единообразных состояний загрузки, ошибки и пустого результата.

### Договорённости интерфейса

- Расчёты (расход, стоимость, экономия, аномалии) выполняет backend, на клиенте их не дублируем.
- Суммы приходят строками (`"18450000.00"`): форматируйте через `formatRub` / `toNumber` из `utils/format.ts`.
- `null` показываем как «нет данных», а не как 0. Пропуск показаний это не нулевое потребление.
- Единицы разных ресурсов не суммируются: суммируются только рубли.
- Скрытие кнопок и страниц по роли (`auth/permissions.ts`, `routes.tsx`) это только удобство. Права проверяет backend.

## 4. Карта экранов и API

Префикс всех маршрутов `/api`. Названия полей сверены с кодом backend.

| Экран | Эндпоинты | Файлы |
| --- | --- | --- |
| Вход | `POST /auth/login` (форма, `username` = email), `GET /auth/me` | `api/auth.ts`, `auth/AuthContext.tsx` |
| Обзор (дашборд) | `GET /analytics/overview`, `/analytics/consumption`, `/analytics/anomalies` | `pages/DashboardPage.tsx`, `api/analytics.ts` |
| Отделения: список | `GET /branches` (`skip`, `limit` до 100, `search`, `region_id`, `branch_type_id`, `sort_by`, `sort_order`) | `pages/BranchesPage.tsx`, `api/branches.ts` |
| Отделения: карточка и форма | `GET/PATCH/DELETE /branches/{id}`, `POST /branches` (обязателен `city`), `GET/POST /branches/{id}/photos` | `pages/BranchCardPage.tsx`, `features/branches/*`, `api/branchDetails.ts` |
| Справочники для форм | `GET /dictionaries/{kind}`, `GET /regions` | `features/branches/lookups.ts` |
| Пользовательские поля | `GET /custom-fields`, `GET/PUT /branches/{id}/custom-values` (тело `{values: {ключ: значение}}`) | `features/branches/DynamicFields.tsx` |
| Счётчики и показания | `GET/POST /meters`, `GET /readings`, `POST /readings` | `features/resources/MetersTab.tsx`, `ReadingModal.tsx` |
| История и расход | `GET /analytics/consumption` | `features/resources/HistoryTab.tsx` |
| Тарифы | `GET/POST /tariffs` | `features/resources/TariffsTab.tsx` |
| Посещаемость | `GET/POST /attendance` | `features/resources/AttendanceTab.tsx` |
| Импорт показаний | `POST /import/readings` (файл CSV/XLSX, колонки `serial_number`, `reading_date`, `value`) | `features/resources/ImportTab.tsx` |
| Экспорт отделений | `GET /export/branches?format=xlsx\|csv&region_id=` | `features/branches/ExportButton.tsx`, `api/exports.ts` |
| Аналитика | `GET /analytics/compare`, `/consumption`, `/anomalies` | `pages/AnalyticsPage.tsx`, `features/analytics/*` |
| Рекомендации | `GET /analytics/recommendations` | `pages/RecommendationsPage.tsx` |
| Эксплуатация (список работ) | `GET /maintenance`, `GET /maintenance/overdue` | `features/maintenance/*`, `features/dictionaries/*`, `/equipment`, `/contractors` |
| Пользователи | `GET/POST/PATCH /users` | `pages/UsersPage.tsx`, `api/users.ts` |
| Помощник | `POST /agent/ask` (`question`, `date_from`, `date_to`) | `pages/AssistantPage.tsx`, `api/agent.ts` |

Параметры аналитики: `date_from` и `date_to` обязательны, период всегда целыми месяцами, порог отклонения `threshold_pct` (по умолчанию 30).

## 5. Роли и права (на уровне интерфейса)

Коды ролей совпадают с backend: `admin`, `regional_manager`, `branch_head`, `employee`, `maintenance`.
Правила кнопок собраны в `src/auth/permissions.ts`, доступ к страницам в `src/routes.tsx`. Область данных (регион, отделение) ограничивает backend.

| Действие | Роли в интерфейсе |
| --- | --- |
| Создать, архивировать отделение | admin |
| Изменить отделение, загрузить фото | admin, regional_manager, branch_head |
| Добавить счётчик | admin, branch_head |
| Внести показание | admin, branch_head, employee |
| Тарифы: просмотр / добавление | admin, regional_manager, branch_head / admin |
| Посещаемость | admin, branch_head |
| Импорт показаний | admin, branch_head, regional_manager |
| Пользователи | admin |

## 6. Что готово

- Вход, выход, роли, обработка 401 и 403, меню по ролям, адаптивный layout (на телефоне меню сворачивается).
- Дашборд, аналитика (сравнение, потребление, аномалии), рекомендации, вкладки аналитики в карточке отделения.
- Реестр отделений: поиск, фильтр по типу, сортировка, пагинация, создание, редактирование, архивирование, фото, экспорт, динамические поля четырёх типов.
- Ресурсы: счётчики, ввод показаний (с расчётом на сервере и предупреждением об отсутствии тарифа), история расхода, тарифы, посещаемость, импорт с отчётом по строкам.
- Список работ с фильтрами и признаком просрочки, сводка просрочек.
- Страница пользователей, ИИ-помощник (запрос через backend, обработка 403, 502, 503).

## 7. Что осталось

Страницы «Эксплуатация», «Оборудование», «Справочники» и вкладка «Оборудование» в карточке отделения подключены.

Прочее:

- Сквозные проверки (вход, создание отделения, показание, перерасход, работа, новое поле, экспорт).
- Фильтр списка отделений по статусу: backend отдаёт только неархивные, архивные в списке не показываются.
- Ссылки на отделения в ответе ИИ-помощника: backend возвращает только текст `answer`.
- Общее число пользователей не отдаётся, список ограничен 100 записями.
- Скриншоты для презентации и проверка в Chrome, Firefox, Edge и Яндекс Браузере.

## 8. Диагностика

| Симптом | Причина и действие |
| --- | --- |
| Сообщение «Сервер не ответил или вернул ошибку (код 500)» сразу при входе | Скорее всего прокси Vite не достучался до backend. Проверьте: backend запущен, `http://127.0.0.1:8000/health` отвечает, в `.env` стоит `VITE_PROXY_TARGET=http://127.0.0.1:8000` (не `localhost`), после правки `.env` перезапущен `npm run dev`. Если backend отвечает, но 500 остаётся, смотрите traceback в консоли backend |
| 401 при входе | Неверный email или пароль (логин это email, например `admin@post.ru`) |
| «Сессия истекла» сразу после входа | В `.env` часть модулей на моках, а часть на реальном backend: мок-токен отвергается сервером. Приведите все `VITE_MOCK_*` к одному значению |
| 403 на странице или действии | Роль не имеет доступа или объект вне области пользователя |
| Фото отделения не открываются | Проверьте, что в dev проксируется `/uploads` (см. `vite.config.ts`), для Docker `location /uploads/` в `nginx.conf` |
| Графики аналитики пустые | Нет показаний или тарифов за период, либо период вне данных. Расход считается по разности соседних месячных показаний |
| Ответ помощника 503 или 502 | Модель не настроена или недоступна на backend, обычная аналитика при этом работает |

Быстрая проверка backend из командной строки:

```bat
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/api/auth/login -d "username=admin@post.ru&password=password123"
```

## 9. Docker

`Dockerfile` собирает frontend и отдаёт его через nginx; `nginx.conf` проксирует `/api/` и `/uploads/` на сервис `api:8000` из docker-compose (имя сервиса и порт при необходимости поправьте). Сборка использует `npm ci` при наличии `package-lock.json`, поэтому файл должен лежать в репозитории.

## 10. Git

Работа ведётся в ветке `feature/frontend` (папка `frontend/` в корне репозитория). Перед отправкой в `develop` проверьте `npm run build` и что в коммите нет `node_modules`, `dist` и `.env`.
