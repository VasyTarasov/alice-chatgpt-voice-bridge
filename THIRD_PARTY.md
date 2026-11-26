# Происхождение компонентов

Оригинальная Windows-интеграция, расширение, PCM-агент, вебпанель, сценарии и документация этого комплекта опубликованы VasyTarasov. Это не переименование и не заявление об авторстве зависимостей.

## Alisa Voice

Автор проекта — [rison1337 и участники](https://github.com/rison1337/Alisa-ChatGPT-voice-assistant). Использован подход VQE tap для Linux-колонок и совместимость Мини 2. Для воспроизводимости указан v0.3.7, git-ref `be31c4a9bb6bb2693d3555da8b5ec94a2bc734ef`, файл `engines/bridge/station/vqe_tap.c`.

VQE tap, его бинарник и другие файлы upstream в публикацию **не включены**. Общая лицензия на их повторное распространение не установлена; получить компонент и проверить условия следует у upstream. `station/profile.sh` этого комплекта — отдельный временный launcher, а не копия upstream profile.sh. Прошивка Яндекса и её библиотеки не распространяются.

## ytm-alice

[SPAWNRYS-ban/ytm-alice](https://github.com/SPAWNRYS-ban/ytm-alice), v0.7.7, commit `3bd066221850231e9acad50f0ea63fc7cda6d0eb`. MIT-уведомление upstream из `licenses/LICENSE` сохранено в [licenses/ytm-alice-MIT.txt](licenses/ytm-alice-MIT.txt). Каталог `integrations/ytm-alice` содержит добавления интеграции и небольшой патч к исходникам; весь player, его бинарники, аккаунт и данные в комплект не входят. При сборке полного плеера сохраняйте уведомления о его транзитивных зависимостях.

## Остальное

- [YAM](https://github.com/nyakokitsu/yam) — внешний менеджер установки на колонку; не включён.
- Python, Go, Chrome и OpenSSH устанавливаются отдельно.
- [websockets](https://github.com/python-websockets/websockets) устанавливается из PyPI; библиотека не vendored.
- Имена Alice/Алиса, Yandex/Яндекс, Chrome, ChatGPT и OpenAI принадлежат соответствующим правообладателям. Интеграция не является официальной и не заявляет их одобрения.
