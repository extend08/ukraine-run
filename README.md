# Ukraine Run

Гра на Unreal Engine 5.7 про справжнє українське місто. Зараз у ній один район: БАМ і Соцмісто в Дніпродзержинську (нині Кам’янське), побудовані за даними OpenStreetMap. Їздиш на Honda Tact AF24 чи в авто, возиш доставку, ходиш пішки.

Поточна версія 0.21, Windows x64. Керування, зміни за версіями й авторів матеріалів описано в [README-UA.md](Unreal/UkraineRun/README-UA.md).

## Стан проєкту

**Лише з цього репозиторію гру поки не зібрати.** Тут є код, карта й інструменти, але немає важких і чужих матеріалів:

| Чого немає | Чому | Де взяти |
| --- | --- | --- |
| Люди MetaHuman | Ліцензія Epic дозволяє використання у грі, але не поширення вихідних файлів | Створює `Tools/mh_cast.py` через акаунт Epic |
| Game Animation Sample, Lyra, Niagara Examples Pack | Те саме | Fab, безкоштовно |
| Скани Quixel Megascans | Те саме, Fab Standard License | Fab, перелік у [Materials-HD-CC0.txt](Unreal/UkraineRun/Content/DniproData/Materials-HD-CC0.txt) |
| Машини, рослини, зброя, звуки, музика | Розмір | Посилання у файлах `*.txt` в [DniproData](Unreal/UkraineRun/Content/DniproData) і в [MUSIC-UA.md](Unreal/UkraineRun/MUSIC-UA.md) |

Код поки розрахований на один район: координати, назви вулиць і будинки записані прямо в `src`. Частина скриптів очікує, що проєкт лежить у `C:\ai`.

## Що де лежить

| Папка | Вміст |
| --- | --- |
| `Unreal/UkraineRun` | Проєкт гри: код C++, налаштування, власні матеріали, скрипти редактора |
| `src` | Генератор міста: з карти OpenStreetMap робить будинки, дороги, двори й текстури |
| `tools/unreal` | Експорт міста й моделей у формат гри, тести |
| `data` | Знімок карти OpenStreetMap і 22 поверхні Poly Haven |

## Як зібрати місто

Потрібні Windows, Python 3.11 і шрифти Arial Bold та Arial Narrow Bold.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m src.build
.\.venv\Scripts\python tools\unreal\export_world.py
~~~

`src.build` створює `build/world.js`, дані карти в `build/map-data` і перелік поверхонь. `export_world.py` ділить місто на тайли й записує їх у `Unreal/UkraineRun/Content/DniproData`.

Базові моделі скутера, автобусів, трамвая, машин і дерев робить `tools/unreal/export_models.cjs`. Йому потрібні Node.js 24 і Chrome:

~~~powershell
npm.cmd ci
npm.cmd run models
~~~

Ця команда перезаписує моделі й текстури в `DniproData`. Після неї треба запустити `car_detail.py` і `transit_detail.py` з `tools/unreal`, бо саме вони роблять детальні машини, автобуси й трамваї.

## Як зібрати гру

Потрібні Unreal Engine 5.7, інструменти C++ Visual Studio 2022, Windows SDK, .NET Framework SDK 4.6.2 або новіший і матеріали з таблиці вище. `Unreal/UkraineRun/Start.cmd` збирає модуль і запускає гру, `Start.cmd -Editor` відкриває редактор. Подробиці й параметри автоматичних перевірок є в [README-UA.md](Unreal/UkraineRun/README-UA.md#проєкт-для-розробки).

## Тести

- `tools/unreal/test_world.py` звіряє експортовані тайли з містом: межі, нормалі, площу кожного матеріалу.
- `tools/unreal/test_drive.cpp` перевіряє рух, гальмування, ходьбу, стіни й камеру при 30, 60, 90 і 120 Гц. Команда компіляції записана на початку файлу.
- `tools/unreal/test_route.py` запускає той самий тест на справжній карті: виїзди, арку, задні ворота школи й коло із 17 точок. **Зараз він не проходить:** шлях від старту кола до першої точки перегороджує підпірна стінка біля АТБ.

## Карта

`src/district.py` задає межі, маршрути й мітки. Локальні осі спрямовані на схід і північ, одиниця — метр, центр початкової ділянки — 48.47092, 34.6762. Поверховість або висота відома лише для частини будівель. Решта висот, фасади, двори й нумерація гаражів приблизні. `src.geodata` перезаписує `data/city.json` новими даними, після цього можуть змінитися ідентифікатори вулиць.

## Ліцензії

- **Код** — [MIT](LICENSE).
- **Карта** (`data/city.json` і зроблені з неї `world.json` та `map-data`) — © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright).
- **Поверхні** в `data/surfaces` — [Poly Haven](https://polyhaven.com/license), CC0 1.0. Джерела й SHA-256 записані в `origin.json`.
- **Матеріали у зібраній грі** мають власні ліцензії, MIT на них не поширюється. Автори перелічені у файлах `*.txt` в [DniproData](Unreal/UkraineRun/Content/DniproData) і в [MUSIC-UA.md](Unreal/UkraineRun/MUSIC-UA.md).
