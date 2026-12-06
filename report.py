"""Сборка PDF из результатов симуляции (без ручного переноса чисел)."""
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextToPath
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
EVIDENCE = ROOT / "evidence"
REPO_URL = os.environ.get("LAB2_REPO_URL", "https://sourcecraft.dev/dushenyov-dan/misis-cloud-lab2-v29")
DARK, MUTE, TEAL, LIGHT = "#1e2938", "#596578", "#226f6c", "#eaf3f2"
plt.rcParams.update({"font.family":"DejaVu Sans", "pdf.fonttype": 42})
A = ("Tapestry", "ping-pong")
S = (("stable", "Стабильная"), ("churn", "Уход и возврат"), ("mass", "Массовый отказ"))


def text(fig, x, y, value, size=10.8, color=DARK, weight="normal", **kw):
    return fig.text(x, y, value, color=color, fontsize=size, weight=weight, va="top", **kw)


def section(fig, y, heading, paragraph):
    text(fig, .085, y, heading, 13, TEAL, "bold")
    props = FontProperties(family="DejaVu Sans", size=10.3)
    measure = TextToPath().get_text_width_height_descent
    lines, line = [], ""
    for word in paragraph.split(" "):
        next_line = f"{line} {word}".strip()
        if line and measure(next_line, props, False)[0] > 489:
            lines.append(line)
            line = word
        else:
            line = next_line
    lines.append(line)
    for i, line in enumerate(lines):
        text(fig, .085, y-.031-i*.019, line, 10.3)
    return y-.042-len(lines)*.019


def page(number, title, kicker):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    text(fig, .085, .946, kicker, 8.6, TEAL, "bold")
    text(fig, .085, .909, title, 24, DARK, "bold")
    fig.add_artist(Rectangle((.085, .051), .83, .00065, transform=fig.transFigure, color="#c9d3df"))
    text(fig, .085, .041, "НИТУ МИСИС  |  Облачные технологии  |  ЛР‑2, вариант 29", 8.1, MUTE)
    text(fig, .915, .041, str(number), 8.1, MUTE, ha="right")
    return fig


def image(fig, name, ypos, height):
    ax = fig.add_axes([.077, ypos, .846, height])
    ax.imshow(mpimg.imread(OUT / name))
    ax.axis("off")


def save(pdf, fig):
    pdf.savefig(fig)
    plt.close(fig)


def fmt(num, places=2):
    return f"{num:,.{places}f}".replace(",", " ").replace(".", ",")


def cover(pdf):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")

    def center(y, line, size=13, bold=False):
        return text(fig, .5, y, line, size, "#171717",
                    "bold" if bold else "normal", ha="center")

    center(.887, "Национальный исследовательский технологический университет", 11.5)
    center(.86, "«МИСИС»", 12)
    center(.696, "Лабораторная работа № 2", 18, True)
    center(.654, "Распределённый поиск", 15)
    center(.616, "Дисциплина «Облачные технологии»", 12)

    text(fig, .45, .493, "Выполнил: Душенев Даниил Денисович", 11)
    text(fig, .45, .464, "Группа: БПМ-23-ПО-1", 11)
    text(fig, .45, .435, "Вариант 29", 11)
    center(.350, "Tapestry и ping-pong", 11.5)
    center(.324, "1 250 узлов, 5% отказов, 15 600 запросов на прогон", 10.5)
    center(.270, "Репозиторий с конфигурацией и скриптами", 10.5)
    center(.246, REPO_URL, 9.4).set_url(REPO_URL)
    center(.115, "Москва, 2026", 11)
    save(pdf, fig)


def methods(pdf):
    fig = page(2, "Методика", "01 · Модель и сценарии")
    section(fig,.84,"Цель","Сравнить цену поиска и устойчивость двух алгоритмов на одном графе и одних запросах. Tapestry использует префиксы идентификаторов и запасные маршруты; ping‑pong не использует индекс ключей.")
    section(fig,.72,"Граф и нагрузка","Неориентированный физический граф: кольцо и до пяти случайных связей от каждого узла, веса рёбер 2–12 мс. Задержка между узлами — по кратчайшему пути. 8 192 возможных ключа, по две копии на разных узлах. На каждом из пяти seed по 15 600 запросов на сценарий и алгоритм за 30 минут; 468 000 записей поиска.")
    section(fig,.578,"Три сценария","Стабильная сеть: никто не выключается. Churn: с 60-й секунды одновременно недоступны 63 узла (5,04%); каждые 30 секунд часть возвращается, а столько же других узлов уходит. Массовый отказ: 63 узла выключаются на 15-й минуте и возвращаются на 18-й. Подложка остаётся связной; отказ выключает только сервис узла.")
    section(fig,.433,"Tapestry","16-ричные идентификаторы. Каждый хоп удлиняет общий префикс как минимум на один символ. В ячейке до трёх ближайших кандидатов, при недоступности основного маршрута проверяется запасной; поиск пробует вторую копию, если первая недостижима. Heartbeat раз в 60 секунд; между проверками сведения могут устареть.")
    section(fig,.303,"Ping‑pong","Источник перебирает общий список адресов с псевдослучайной стартовой позиции. Каждый живой получатель отвечает, найден ли ключ. Неответивший адрес стоит 100 мс; этот же лимит на отдельную попытку используется в Tapestry. Общий дедлайн поиска 40 с не позволяет почти всем линейным поискам проигрывать только из‑за короткого лимита.")
    section(fig,.166,"Границы модели","Адреса двух реплик для Tapestry известны заранее; публикация объектов не моделируется. Нет очередей и перегрузки каналов. Состояние сети фиксируется на старте запроса, так что отказы в середине одного поиска не учитываются. Задержки вычислены, а не измерены.")
    save(pdf,fig)


def results(pdf, table):
    fig = page(3,"Результаты","02 · Сводка пяти запусков")
    text(fig,.085,.849,"Среднее ± стандартное отклонение. Успех рассчитан по всем запросам.",10.5,MUTE)
    rows=[]
    for key, lab in S:
        for algo in A:
            r=table.loc[(key,algo)]
            rows.append([lab,algo,
                         fmt(r.hops,1)+" ± "+fmt(r.hops_sd,1),
                         fmt(r.latency,1)+" ± "+fmt(r.latency_sd,1),
                         fmt(r.messages,1)+" ± "+fmt(r.messages_sd,1),
                         fmt(r.success,3)])
    ax=fig.add_axes([.078,.663,.844,.147]); ax.axis("off")
    grid=ax.table(cellText=rows, colLabels=["Сценарий","Алгоритм","Хопы","Задержка, мс","Сообщения","Успех, %"],
                  cellLoc="center",bbox=[0,0,1,1],colWidths=[.18,.15,.15,.23,.17,.12])
    grid.auto_set_font_size(False); grid.set_fontsize(8.1)
    for (i,j),cell in grid.get_celld().items():
        cell.set_edgecolor("white")
        cell.set_facecolor(TEAL if i==0 else ("#edf4f4" if i % 2 else "#f3eff7"))
        if i==0: cell.set_text_props(color="white",weight="bold")
    image(fig,"overview.png",.235,.402)
    text(fig,.085,.230,"Рис. 1. Первые три метрики на логарифмической шкале.",9.2,MUTE)
    section(fig,.184,"Как считали показатели","Хоп — доставленная передача запроса до получения результата, ответы в хопы не входят. Трафик включает запросы, ответы и неудачные отправки. Успех считается по всем запросам; задержка и хопы — только по успешным. В results/summary.csv есть p95, разброс успеха по seed и трафик по всем попыткам.")
    save(pdf,fig)


def tradeoffs(pdf, table, rec):
    fig=page(4,"Цена и устойчивость","03 · Разбор результатов")
    image(fig,"hops_distribution.png",.665,.193)
    text(fig,.085,.653,"Рис. 2. Медиана, квартили и 5–95-й перцентили числа хопов.",9.2,MUTE)
    image(fig,"state_and_maintenance.png",.43,.197)
    text(fig,.085,.415,"Рис. 3. Размер таблиц и средний служебный трафик по сценариям.",9.2,MUTE)
    st,base=table.loc[("stable","Tapestry")],table.loc[("stable","ping-pong")]
    m=rec["mass"]
    section(fig,.371,"Зачем нужна таблица","В стабильной сети задержка Tapestry составила "+fmt(st.latency,1)+" мс против "+fmt(base.latency/1000,2)+" с. Префикс сокращает число кандидатов на каждом хопе; ping‑pong последовательно спрашивает сотни узлов. Tapestry держит "+fmt(st.entries,1)+" записи на узел вместо "+fmt(base.entries,0)+" у статического каталога ping‑pong, но платит за опрос соседей.")
    section(fig,.244,"Что дали запасные маршруты","Во время массового отказа успех составил "+fmt(m["Tapestry"]["during_pct"],2)+"% у Tapestry и "+fmt(m["ping-pong"]["during_pct"],2)+"% у ping‑pong. У обоих одна схема репликации; различие усиливается тем, что ping‑pong ждёт тайм-ауты недоступных узлов при длинном переборе.")
    section(fig,.146,"Вывод","При 1 250 узлах Tapestry требует меньше хопов и сообщений. Служебный трафик — плата за этот выигрыш; результат нельзя переносить на произвольные задержки и модели отказа.")
    save(pdf,fig)


def timelines(pdf):
    for i,(sc,lab) in enumerate(S,5):
        fig = page(i,lab,"04 · Метрики во времени")
        image(fig,f"timeline_{sc}.png",.195,.66)
        note = ("Оранжевым отмечены 15–18-я минуты: 63 узла недоступны." if sc == "mass"
                else "Окна по 30 секунд; объединены пять прогонов.")
        text(fig, .085, .165, note, 9.2, MUTE)
        save(pdf,fig)


def recovery(pdf, rec):
    fig=page(8,"Восстановление","05 · Отказы и воспроизводимость")
    image(fig,"recovery.png",.58,.264)
    text(fig,.085,.580,"Рис. 4. Массовый отказ на 15-й минуте; возврат узлов на 18-й.",9.2,MUTE)
    r=rec["mass"]
    c=rec["churn"]
    def seconds(val):
        return "не зафиксировано" if val is None else f"{val} с"
    section(fig,.533,"Критерий восстановления","Первое из двух последовательных 30‑секундных окон на уровне не ниже собственной базы минус 0,5 п. п. Для массового отказа база — 5 минут перед событием, для churn — первые 60 секунд. Значение 0 с означает, что первое окно уже удовлетворяет критерию; изменения внутри окна не разрешаются.")
    section(fig,.399,"Время после события","Массовый отказ: Tapestry "+seconds(r["Tapestry"]["after_failure_s"])+", ping‑pong "+seconds(r["ping-pong"]["after_failure_s"])+". После возврата узлов: "+seconds(r["Tapestry"]["after_restart_s"])+" и "+seconds(r["ping-pong"]["after_restart_s"])+". После первого включения churn: "+seconds(c["Tapestry"]["after_first_drop_s"])+" и "+seconds(c["ping-pong"]["after_first_drop_s"])+" соответственно.")
    section(fig,.286,"Как повторить","На Ubuntu 22.04: python3 -m unittest -v; python3 simulate.py; python3 analyze.py; python3 report.py. Код, требования к окружению, результаты и конфигурация включены в комплект. Seed: 29, 129, 229, 329, 429.")
    section(fig,.168,"Источник алгоритма","B. Y. Zhao et al. Tapestry: A Resilient Global-Scale Overlay for Service Deployment. IEEE JSAC, 22(1), 2004. DOI: 10.1109/JSAC.2003.818784.")
    link=text(fig,.085,.077,"Статья авторов Tapestry (PDF)",9.2,TEAL)
    link.set_url("https://oceanstore.cs.berkeley.edu/publications/papers/pdf/tapestry_jsac.pdf")
    save(pdf,fig)


def proof(pdf):
    fig = page(9, "Запуск и тесты", "Приложение")
    ax = fig.add_axes([.085, .410, .83, .459])
    ax.imshow(mpimg.imread(EVIDENCE / "run-config.png"))
    ax.axis("off")
    text(fig, .085, .404, "Рис. 5. Конфигурация и сохранённый журнал пяти прогонов.", 9.6, MUTE)
    ax = fig.add_axes([.085, .145, .83, .23])
    ax.imshow(mpimg.imread(EVIDENCE / "tests.png"))
    ax.axis("off")
    text(fig, .085, .135, "Рис. 6. Вывод повторного запуска unit-тестов: 7 из 7 прошли.", 9.6, MUTE)
    save(pdf, fig)

    fig = page(10, "Сводка файлов результатов", "Приложение")
    ax = fig.add_axes([.085, .265, .83, .60])
    ax.imshow(mpimg.imread(EVIDENCE / "metrics.png"))
    ax.axis("off")
    text(fig, .085, .24, "Рис. 7. Задержка, p95, доля успеха и время восстановления.", 9.6, MUTE)
    text(fig, .085, .207, "Источник: results/summary.csv и results/recovery.json.", 9.6, MUTE)
    save(pdf, fig)


def main():
    table=pd.read_csv(OUT/"summary.csv").set_index(["scenario","algorithm"])
    rec=json.loads((OUT/"recovery.json").read_text())
    with PdfPages(ROOT/"lab2-cloud-v29-final.pdf",metadata={"Title":"ЛР-2. Распределённый поиск","Author":"Даниил Душенев"}) as pdf:
        cover(pdf); methods(pdf); results(pdf,table); tradeoffs(pdf,table,rec)
        timelines(pdf); recovery(pdf,rec); proof(pdf)


if __name__=="__main__":
    main()
