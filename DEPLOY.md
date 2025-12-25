# Деплой на Railway.app

## Шаг 1: Создай аккаунт
1. Зайди на https://railway.app
2. Зарегистрируйся через GitHub

## Шаг 2: Загрузи код на GitHub
1. Создай репозиторий на GitHub
2. Загрузи проект:
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/ТВОЙ_ЮЗЕРНЕЙМ/nrtk-schedule-bot.git
git push -u origin main
```

## Шаг 3: Создай проект в Railway
1. Нажми "New Project"
2. Выбери "Deploy from GitHub repo"
3. Выбери свой репозиторий

## Шаг 4: Настрой переменные окружения
В Railway зайди в Settings → Variables и добавь:

```
BOT_TOKEN=8438435663:AAHk6mEPBhnQsVrYyyV7egomA7OgWc0FOMA
DB_HOST=2.nntc.nnov.ru
DB_PORT=6543
DB_NAME=postgres_user_32
DB_USER=postgres_user_32
DB_PASSWORD=89081503255
DB_SCHEMA=nrtc
CHECK_INTERVAL=1800
```

## Шаг 5: Деплой!
Railway автоматически задеплоит бота после добавления переменных.

## Проверка
- Логи: в Railway → Deployments → View Logs
- Бот должен отвечать в Telegram

## Бесплатный лимит Railway
- 500 часов в месяц (хватит на весь месяц если один проект)
- После исчерпания лимита бот остановится до следующего месяца
