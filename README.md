# KazEnergy Analytics System

## Запуск

```bash
pip install -r requirements.txt
python app.py
```

Откройте http://localhost:5000

## Первый запуск
База данных создаётся автоматически. Если модели не обучены — зайдите на /retrain.

## Структура
- db/          — SQLite база данных и схема
- ml/          — 10 ML-моделей (обучение и сохранённые веса)
- static/      — CSS и графики 
- templates/   — HTML-шаблоны Flask
- app.py       — главное Flask-приложение
