# Установка OpenApoc RU / Installing OpenApoc RU

[Русский](#русский) · [English](#english)

## Русский

Нужны OpenApoc `20260408` для Windows и установленная X-COM: Apocalypse. [Скачать OpenApoc_RU_0.3.4_FULL.zip](https://github.com/GeroyAnekdotov/OpenApoc-RU/releases/download/v0.3.4/OpenApoc_RU_0.3.4_FULL.zip)

### Установка

1. Распакуйте архив рядом с `OpenApoc.exe` и объедините папки `data`.
2. В OpenApoc Launcher включите `openapoc_ru` после `base`.
3. Выберите русский язык и запустите игру.

### Обновление

Закройте игру и Launcher. Переместите старую папку `data/mods/openapoc_ru` за пределы `data/mods` и сохраните копию `data/languages/ru_RU/LC_MESSAGES/openapoc.mo`, если файл есть. Затем установите новую версию по тем же трём шагам. Старые сохранения лучше проверять на копиях.

### Удаление

Отключите `openapoc_ru` в Launcher, верните прежний язык и закройте Launcher. Удалите папку `data/mods/openapoc_ru` и файл `data/languages/ru_RU/LC_MESSAGES/openapoc.mo`, добавленный русификатором. Если там раньше был другой `openapoc.mo`, верните его из резервной копии.

Имена и описания могут остаться на русском в уже сохранённой кампании. Чтобы вернуться к её прежнему состоянию, загрузите сохранение, сделанное до установки.

### Если русский язык не появился

Проверьте, что `data/mods/openapoc_ru/modinfo.xml` и `data/languages/ru_RU/LC_MESSAGES/openapoc.mo` лежат по этим путям относительно папки с `OpenApoc.exe`.

## English

You’ll need OpenApoc `20260408` for Windows and an installed copy of X-COM: Apocalypse. [Download OpenApoc_RU_0.3.4_FULL.zip](https://github.com/GeroyAnekdotov/OpenApoc-RU/releases/download/v0.3.4/OpenApoc_RU_0.3.4_FULL.zip)

### Install

1. Extract the archive next to `OpenApoc.exe` and merge the `data` folders.
2. In the OpenApoc Launcher, enable `openapoc_ru` after `base`.
3. Select Russian and start the game.

### Update

Close the game and the Launcher. Move the old `data/mods/openapoc_ru` folder out of `data/mods`. If `data/languages/ru_RU/LC_MESSAGES/openapoc.mo` exists, back it up. Then follow the same three installation steps. Try older saves on copies.

### Uninstall

Disable `openapoc_ru` in the Launcher, switch back to your previous language, and close the Launcher. Remove the `data/mods/openapoc_ru` folder and the `data/languages/ru_RU/LC_MESSAGES/openapoc.mo` file installed by the translation. If you had an `openapoc.mo` there before installing, restore it from your backup.

A saved campaign may still contain Russian names and descriptions. Load a save from before installation to get the old campaign text back.

### If Russian doesn’t show up

From the folder containing `OpenApoc.exe`, check that both `data/mods/openapoc_ru/modinfo.xml` and `data/languages/ru_RU/LC_MESSAGES/openapoc.mo` are in place.
