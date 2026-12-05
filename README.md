# ЛР‑2. Распределённый поиск, вариант №29

Даниил Душенев, БПМ‑23‑ПО‑1. Курс «Облачные технологии / Глобальные сети», МИСИС.

Модель сравнивает префиксную маршрутизацию Tapestry с последовательным ping‑pong на одинаковых топологиях и потоках запросов. Это учебная модель, а не полная реализация протокола Tapestry. Никакие внешние машины не нужны.

## Запуск

Python 3.10+ и библиотеки из requirements.txt. На подготовленной Ubuntu они уже имелись. В отдельной среде:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python simulate.py
python analyze.py
python report.py
```

* config.json — параметры варианта, модели и пять фиксированных seed.
* simulate.py — граф, трассы отказов, маршрутизация, отдельный учёт запросов и служебного трафика.
* analyze.py — сводка, временные ряды, рисунки, порог восстановления.
* report.py — воспроизводимая сборка PDF.
* results/summary.csv, timeline.csv и recovery.json — реальные результаты прогона.
* results/requests.csv и maintenance.csv — сырые журналы; создаются simulate.py, в раздачу не входят.

Для получения локального репозитория из комплекта: `git clone lab2-v29.bundle`. Открывать публичный доступ к исходникам не требовалось, поэтому HTTPS-адрес для сдачи ещё не добавлен. Если Moodle требует онлайн-ссылку, поместите архив исходников в доступный преподавателю репозиторий и подставьте адрес в титульный лист.

Источник: Zhao et al., *Tapestry: A Resilient Global-Scale Overlay for Service Deployment*, IEEE JSAC 22(1), 2004 (https://oceanstore.cs.berkeley.edu/publications/papers/pdf/tapestry_jsac.pdf).
