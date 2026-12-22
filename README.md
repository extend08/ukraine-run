# Ukraine Run

Гра на Unreal Engine 5.7 про справжнє українське місто. Зараз у ній один район: БАМ і Соцмісто в Дніпродзержинську (нині Кам’янське), побудовані за даними OpenStreetMap. Їздиш на Honda Tact AF24 чи в авто, возиш доставку, ходиш пішки.

Поточна версія 0.21, Windows x64. Керування, зміни за версіями й авторів матеріалів описано в [README-UA.md](Unreal/UkraineRun/README-UA.md).

## Як запустити

Потрібні Windows x64 і:

- [Unreal Engine 5.7](https://www.unrealengine.com/download) з Epic Games Launcher, близько 34 ГБ;
- [Visual Studio 2022](https://visualstudio.microsoft.com/vs/older-downloads/) або Build Tools з компонентом «Розробка класичних застосунків мовою C++», Windows SDK і .NET Framework SDK 4.6.2 чи новішим;
- [Python 3.11](https://www.python.org/downloads/), [Node.js](https://nodejs.org/) 24 і Google Chrome;
- близько 5 ГБ вільного місця для самого проєкту.

~~~powershell
git clone https://github.com/extend08/ukraine-run.git
cd ukraine-run
.\Setup.cmd
.\Unreal\UkraineRun\Start.cmd
~~~

`Setup.cmd` ставить пакети Python і Node, будує місто з карти, а потім моделі, дерева й людей. Це кілька хвилин. Повторний запуск починає з першого кроку, який змінився, решту пропускає. Якщо якийсь крок не вдався, команда покаже помилку й шлях до журналу.

`Start.cmd` компілює гру й запускає її. **Перший запуск довгий, орієнтовно 30–40 хвилин:** рушій готує матеріали та непряме світло для всього міста. Вікно гри спершу може кілька хвилин не відповідати, це нормально. Далі гра стартує швидко. `Start.cmd -Editor` відкриває редактор.

## Чого немає в репозиторії

Гра працює і без цих матеріалів, лише простіша на вигляд: без музики й моделі пістолета, зі спрощеними людьми, машинами й текстурами.

| Чого немає | Чому | Де взяти |
| --- | --- | --- |
| Люди MetaHuman | Ліцензія Epic дозволяє використання у грі, але не поширення вихідних файлів | Створює `Tools/mh_cast.py` через акаунт Epic |
| Game Animation Sample, Lyra, Niagara Examples Pack | Те саме | Fab, безкоштовно |
| Скани Quixel Megascans | Те саме, Fab Standard License | Fab, перелік у [Materials-HD-CC0.txt](Unreal/UkraineRun/Content/DniproData/Materials-HD-CC0.txt) |
| Детальні машини, рослини, зброя, звуки, музика | Розмір | Посилання у файлах `*.txt` в [DniproData](Unreal/UkraineRun/Content/DniproData) і в [MUSIC-UA.md](Unreal/UkraineRun/MUSIC-UA.md) |

Їх додають скрипти `import_*.py` і `surfaces_hd.py` з `tools/unreal` та скрипти з `Unreal/UkraineRun/Tools`. Частина з них поки очікує, що проєкт лежить у `C:\ai`.

## Як додати своє

Код поки розрахований на один район: координати, назви вулиць і будинки записані прямо в `src`. Додати ціле місто ще складно, а от покращити цей район уже можна:

1. Зміни потрібний файл у `src` або `tools/unreal`.
2. Запусти `Setup.cmd`, він повторить змінений крок і все після нього, а потім `Start.cmd`.
3. Перевір місто командою `.\.venv\Scripts\python tools\unreal\test_world.py` і надішли pull request.

## Що де лежить

| Папка | Вміст |
| --- | --- |
| `Unreal/UkraineRun` | Проєкт гри: код C++, налаштування, власні матеріали, скрипти редактора |
| `src` | Генератор міста: з карти OpenStreetMap робить будинки, дороги, двори й текстури |
| `tools/unreal` | Експорт міста й моделей у формат гри, тести. Порядок кроків записаний у `prepare.py` |
| `data` | Знімок карти OpenStreetMap і 22 поверхні Poly Haven |

## Тести

- `tools/unreal/test_world.py` звіряє експортовані тайли з містом: межі, нормалі, площу кожного матеріалу.
- `tools/unreal/test_drive.cpp` перевіряє рух, гальмування, ходьбу, стіни й камеру при 30, 60, 90 і 120 Гц. Команда компіляції записана на початку файлу.
- `tools/unreal/test_route.py` запускає той самий тест на справжній карті: виїзди, арку, задні ворота школи й коло із 17 точок. **Зараз він не проходить:** шлях від старту кола до першої точки перегороджує підпірна стінка біля АТБ.
- `-DniproCheck` та інші перевірки самої гри описані в [README-UA.md](Unreal/UkraineRun/README-UA.md#проєкт-для-розробки). Без музики `-DniproCheck` зупиняється на клавіші N.

## Карта

`src/district.py` задає межі, маршрути й мітки. Локальні осі спрямовані на схід і північ, одиниця — метр, центр початкової ділянки — 48.47092, 34.6762. Поверховість або висота відома лише для частини будівель. Решта висот, фасади, двори й нумерація гаражів приблизні. `src.geodata` перезаписує `data/city.json` новими даними, після цього можуть змінитися ідентифікатори вулиць.

## Ліцензії

- **Код** — [MIT](LICENSE).
- **Карта** (`data/city.json` і зроблені з неї `world.json` та `map-data`) — © OpenStreetMap contributors, [ODbL 1.0](https://www.openstreetmap.org/copyright).
- **Поверхні** в `data/surfaces` — [Poly Haven](https://polyhaven.com/license), CC0 1.0. Джерела й SHA-256 записані в `origin.json`.
- **Матеріали у зібраній грі** мають власні ліцензії, MIT на них не поширюється. Автори перелічені у файлах `*.txt` в [DniproData](Unreal/UkraineRun/Content/DniproData) і в [MUSIC-UA.md](Unreal/UkraineRun/MUSIC-UA.md).
