# city-walk — PS1 City Walker

3D-«ходилка» по реальному Железногорску (Красноярский край): PS1-стилистика, Three.js, один самодостаточный HTML-файл на версию. Двойной клик — играется, без сервера и интернета.

## Быстрый старт

Открыть последний релиз в браузере:

```
releases/city_v1.1.293.html
```

Ничего устанавливать не нужно. Всё внутри файла: геометрия города, рельеф, лес, звук, HUD.

## Что внутри

| Слой | Что это | Откуда |
|---|---|---|
| Город | ~2 200 зданий, 3 042 дороги, вода, landuse | OpenStreetMap, выгрузка Overpass 2026-11-03 |
| Рельеф | сетка высот | Copernicus GLO-30 DEM |
| Лес | маска деревьев, ~221 000 деревьев | ESA WorldCover 2021, тайл N54E093 |
| Этажность | приоритет: ручное → gkh2 → OSM → оценка | `1.0/gkh2.csv`, OSM, `map/building_db.csv` |

## Структура репозитория

```
releases/          готовые HTML (по одному на версию) + промежуточные JSON
tools/             скрипты сборки (Python)
data/raw/          входные данные сборки: DEM, WorldCover, CITY/TERRAIN/FOREST
data/intermediate/ JSON, извлечённый из релизов — для пересборки
1.0/               прототипы: city_v6, glb-модели, полный экспорт карты
map/               OSM-выгрузка, geojson, Geofabrik gpkg
legacy/            архив старых скриптов и версий (ничего не удалено)
DEVLOG.md          журнал решений — главный источник истории
RELEASES.md        таблица версий и счётчиков
CHANGELOG.md       краткая история изменений
```

## Как собрать

Новая версия собирается из предыдущего релиза плюс патчи. Полная сборка с нуля
(из DEM, WorldCover, OSM) нужна только при замене исходных данных.

```
pip install -r requirements.txt

python3 tools/build.py --list     # что будет применено
python3 tools/build.py --verify   # база воспроизводится байт-в-байт
python3 tools/build.py            # собрать релиз по config.yaml
python3 tools/check.py --require-offline   # проверки: JS, данные, отсутствие сети
```

Правка — файл в `patches/` (см. `patches/README.md`), версия и база — в `config.yaml`.
Скриптов `make293.py` в корне больше не появляется.

Восстановить JSON из готового релиза (ничего не ломает):

```
python3 tools/extract_release.py releases/city_v1.1.293.html
```

Подробности — в `AGENTS.md`.

## Документация

- `AGENTS.md` — вход для ИИ-сессии: правила, что нельзя трогать, как собирать
- `docs/IDEAS_QUEUE.md` — очередь правок по игре, разбитая на патчи с приоритетами
- `ARCHITECTURE.md` — конвейер и форматы данных
- `DATA_SOURCES.md` — источники, лицензии, рамки
- `ATTRIBUTION.md` — обязательные атрибуции
- `CHANGELOG.md` — что менялось и кем

## Лицензии данных

OpenStreetMap — ODbL 1.0. Copernicus DEM — свободная, с указанием источника. ESA WorldCover — CC BY 4.0. Подробнее в `ATTRIBUTION.md`. Атрибуция OSM встроена в HTML (требование ODbL).
