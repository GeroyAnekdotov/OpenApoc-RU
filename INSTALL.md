# Установка OpenApoc RU / Installing OpenApoc RU

Эта инструкция относится к локальной копии FULL. Установочный архив сейчас недоступен для публичной загрузки. / These steps apply to a local copy of FULL. The installer is currently unavailable for public download.

## Русский

Поддерживается OpenApoc `20260408` под Windows. Архив — `OpenApoc_RU_0.3.4_FULL.zip`.

### Установка

1. Распакуйте архив в корень OpenApoc, рядом с `OpenApoc.exe`, и объедините папку `data` с существующей.
2. В OpenApoc Launcher включите `openapoc_ru` после `base`.
3. Выберите русский язык (`ru_RU.UTF-8`) и запустите игру.

### Обновление

Закройте игру и Launcher. Переместите старую папку `data/mods/openapoc_ru` за пределы `data/mods` для отката. Сохраните копию `data/languages/ru_RU/LC_MESSAGES/openapoc.mo`, если файл есть. Выполните три шага установки с новым архивом. Старые сохранения проверяйте на копиях.

### Удаление

Отключите `openapoc_ru` в Launcher и верните прежний язык. Закройте Launcher. Удалите папку `data/mods/openapoc_ru` и установленный русификатором `data/languages/ru_RU/LC_MESSAGES/openapoc.mo`. Если до установки там был другой каталог, восстановите его резервную копию. Сохранённая кампания может содержать русские имена и описания. Для возврата к состоянию до установки используйте резервную копию сохранения.

### Проверка

Хеш архива можно сверить с `OpenApoc_RU_0.3.4_FULL.zip.sha256` командой `Get-FileHash -Algorithm SHA256 .\OpenApoc_RU_0.3.4_FULL.zip`. Если Launcher не видит мод, проверьте путь `data/mods/openapoc_ru/modinfo.xml` от корня игры. Для игровых сообщений проверьте `data/languages/ru_RU/LC_MESSAGES/openapoc.mo`.

## English

This release supports OpenApoc `20260408` on Windows. Use `OpenApoc_RU_0.3.4_FULL.zip`.

### Install

1. Extract the archive into the OpenApoc folder containing `OpenApoc.exe` and merge the `data` folder.
2. In the OpenApoc Launcher, enable `openapoc_ru` after `base`.
3. Select Russian (`ru_RU.UTF-8`) and launch the game.

### Update

Close the game and Launcher. Move the old `data/mods/openapoc_ru` folder outside `data/mods` so you can roll back. Back up `data/languages/ru_RU/LC_MESSAGES/openapoc.mo` if it exists. Follow the three installation steps with the new archive. Use copies when testing older saves.

### Uninstall

Disable `openapoc_ru` in the Launcher and restore your previous language. Close the Launcher. Remove `data/mods/openapoc_ru` and the installed `data/languages/ru_RU/LC_MESSAGES/openapoc.mo`. Restore your backup if another catalog was there before installation. A saved campaign can retain Russian names and descriptions. Use a pre-installation save backup to return to that state.

### Verify

Compare `Get-FileHash -Algorithm SHA256 .\OpenApoc_RU_0.3.4_FULL.zip` with `OpenApoc_RU_0.3.4_FULL.zip.sha256`. If the Launcher cannot find the localization, verify that `data/mods/openapoc_ru/modinfo.xml` exists relative to the game root. For game messages, check for `data/languages/ru_RU/LC_MESSAGES/openapoc.mo`.
