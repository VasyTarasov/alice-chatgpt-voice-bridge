# Установка исходного комплекта

Это ручная интеграция для уже подготовленной колонки. Публичные вспомогательные скрипты обобщены после рабочего локального внедрения; полный прогон на чистом ПК отдельно не выполнялся. Сначала изучите состав и сохраните доступ по SSH.

## 1. Среда

Нужны Windows 11, Python 3.12, Node.js 20+ для тестов, Go для сборки ARM64-агента и уже установленный root/SSH на Мини 2. Музыкальный обработчик основан на `ytm-alice` v0.7.7. Для готового VQE tap нужна отдельная ARM32-библиотека соответствующего upstream-проекта.

```powershell
git clone https://github.com/VasyTarasov/alice-chatgpt-voice-bridge.git
cd alice-chatgpt-voice-bridge
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/init_config.py
```

## 2. Локальные настройки

Файлы `runtime/config.json`, `runtime/voice-runtime.json`, `runtime/local_paths.json` игнорируются Git и не должны публиковаться.

- В `config.json` замените документационные `192.0.2.10`/`.11` адресами своих колонок, укажите пути к собственным SSH-ключам и `known_hosts`. Имена ключей в примере — только ссылки, самих ключей в комплекте нет.
- Проверьте ключ хоста независимым способом и добавьте запись с алиасом `alice-station1`/`alice-station2` в выбранный `known_hosts`. `StrictHostKeyChecking=yes` специально сохранён. Автоматически доверять неизвестному ключу не нужно.
- Для одной колонки удалите вторую из `config.json` и оставьте только её ID в `voice-runtime.json` → `stations`. Не заполняйте `wake_stations` вручную: его ведёт управление устройствами.
- В `local_paths.json` задайте существующий отдельный профиль Chrome, в котором вы вручную вошли в ChatGPT. Можно указать существующий профиль интеграции Gateway; согласуйте общий lock по [инструкции](GATEWAY.md).
- Профиль по умолчанию `.local/browser-profile` — относительный пример. Он не создаётся автоматически и не содержит входа. Не копируйте чужие cookies и не указывайте основной повседневный профиль Chrome.
- Для вебпанели по умолчанию используется `127.0.0.1`. Доступ с телефона требует осознанно выбрать адрес локальной сети в `listen` и ограничить доступ брандмауэром. Панель управляет устройствами без собственной системы пользователей.

## 3. Браузер

Следуйте [BROWSER.md](BROWSER.md): загрузите распакованное `extension/`, скопируйте его ID в `runtime/voice-runtime.json`, выберите отдельную вкладку ChatGPT кнопкой расширения. В публичном manifest нет фиксированного ключа: ID зависит от вашей установки.

## 4. Подготовка колонки

Сборка исходного PCM-агента:

```powershell
.\.venv\Scripts\python.exe scripts/build_station.py
```

VQE tap не включён в релиз. Исходная зависимость: [Alisa Voice v0.3.7, `engines/bridge/station/vqe_tap.c`](https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/be31c4a9bb6bb2693d3555da8b5ec94a2bc734ef/engines/bridge/station/vqe_tap.c). Получите её самостоятельно из upstream и изучите применимые условия использования. Пример сборки в среде с Clang/LLD и ARM target:

```sh
clang --target=arm-linux-gnueabihf -march=armv7-a -mfpu=neon \
  -mfloat-abi=hard -O2 -fPIC -shared -fuse-ld=lld -nostdlib \
  -Wl,--hash-style=both vqe_tap.c -o vqe_tap.so
```

Библиотека должна быть ARM32 ELF, агент — ARM64 ELF. Скрипт ниже допускает только проверенную модель, прошивку и SHA-256 штатной VQE-библиотеки. Он формирует копию штатного launch с preload только у `--platformd`, загружает в `/data/opt/codex-voice` с проверкой целостности и оставляет штатный vendor launch без изменений:

```powershell
.\.venv\Scripts\python.exe scripts/stage_station.py 1 --vqe-tap C:/path/to/vqe_tap.so
# Повторить с ID 2 для второй колонки, если нужна.
```

Если мостовой профиль уже работает, сначала отключите его командой `voice_station_control.py stop 1`. При неизвестной прошивке stage прекращается: обход проверки не входит в инструкцию.

## 5. Обработчик «Алиса, GPT»

Используется существующий `ytm-alice`, потому что он уже получает события распознавания Алисы. Музыка YouTube не обязана играть, но daemon должен быть запущен. Нужен отдельный чистый исходный checkout фиксированной версии:

```powershell
git clone https://github.com/SPAWNRYS-ban/ytm-alice.git .local/ytm-alice
git -C .local/ytm-alice checkout 3bd066221850231e9acad50f0ea63fc7cda6d0eb
.\.venv\Scripts\python.exe integrations/ytm-alice/apply.py .local/ytm-alice
Push-Location .local/ytm-alice/source
$env:GOOS='linux'; $env:GOARCH='arm64'; $env:CGO_ENABLED='0'
go test -c -o ../../../build/ytm-integration-tests-arm64
go build -trimpath -ldflags='-s -w' -o ../../../build/ytm-alice-arm64 .
Remove-Item Env:GOOS,Env:GOARCH,Env:CGO_ENABLED
Pop-Location
```

На Go-среде должны выполняться требования upstream `go.mod`. В Windows здесь выполняется кросс-компиляция; upstream использует Linux-системные вызовы, поэтому нативный `go test` на Windows не работает. На Linux можно выполнить `go test -run 'TestGPTPrefixIsolation|TestExplicitYouTubeRouting' .`; CI делает эту проверку отдельно. Скрипт требует точный commit и чистые отслеживаемые файлы, добавляет GPT-hook, явный YouTube routing и резервный media relay. Лицензия upstream сохранена в `licenses/ytm-alice-MIT.txt`.

Установка собранного плеера — отдельный ручной этап по правилам вашей установки YAM/ytm-alice. Сохраните существующий бинарник, остановите daemon, проверьте архитектуру и SHA-256 загруженного файла, замените **только разрешённый путь бинарника** и запустите daemon. Не заменяйте каталог данных/аккаунта, настройки или cookies. Этот комплект не выполняет замену плеера автоматически.

В конфигурации плеера оставьте `youtube_only=false`, чтобы обычные музыкальные запросы остались Алисе. Патч не должен запускаться поверх произвольной другой версии.

## 6. Запуск

Для первоначальной диагностики удобны два отдельных терминала:

```powershell
.\.venv\Scripts\python.exe runtime/server.py
# Второй терминал:
.\.venv\Scripts\python.exe runtime/voice_runtime.py
```

Запустите профиль через `runtime/launch_voice_browser.py`, подключите расширение и добейтесь `armed=true` в `http://127.0.0.1:8771/status`. После этого:

```powershell
.\.venv\Scripts\python.exe runtime/voice_station_control.py enable 1
# или enable 2 / enable all
```

Включение временно перезапускает приложения колонки с мостовым профилем. Защитный guard вернёт штатный запуск через 180 секунд, если проверка микрофона не завершится успешно. После пробы не менее 16000 отсчётов управление фиксирует профиль и включает обработчик с правильным ID колонки.

Для обычного запуска после настройки: `powershell -File scripts/start.ps1`. Начальная ручная настройка браузера может быть нужна после перезапуска Chrome или обновления расширения. Для видимого окна настройки см. BROWSER.md. Установка автозапуска Windows не выполняется; при необходимости добавьте вызов start.ps1 в собственный менеджер служб.

## 7. Остановка и возврат

```powershell
.\.venv\Scripts\python.exe runtime/voice_station_control.py stop 1
# stop all — для всех настроенных колонок
```

Команда снимает `enabled` и возвращает штатный профиль приложений выбранной колонки. Аккаунты и пользовательские данные не удаляются. `scripts/stop.ps1` дополнительно останавливает именно runtime этого комплекта; панель, SSH-туннели и Chrome сохраняются. Если колонка недоступна, повторите восстановление после её появления в сети.

После перезагрузки колонки vendor launch остаётся штатным; для восстановления временного мостового профиля выполните `voice_station_control.py ensure`. Полный reboot/autostart сценарий на второй колонке не заявлен как проверенный.
