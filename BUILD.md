# Исходники и сборка / Source and build inputs

В репозитории доступны инструменты сборки, Lua-загрузчик названий города, таблица транслитерации имён, глоссарий и сведения для проверки входов. Для воспроизведения FULL требуются локальные словари reviewed.json и overrides.json, исторические каталоги MO и PO и данные OpenApoc из установленной игры. Используйте собственную законно приобретённую копию X-COM: Apocalypse и штатное извлечение ресурсов OpenApoc. Сборщик проверяет входы по baseline.json.

The repository includes the build tools, the Lua loader for city names, the name transliteration table, the glossary, and input verification data. Reproducing FULL requires locally supplied reviewed.json and overrides.json, historical MO and PO catalogs, and game data extracted by OpenApoc from a lawful copy of X-COM: Apocalypse. The builder verifies these inputs against baseline.json.

```sh
python tools/build.py --help
python tools/build.py --baseline PATH_TO_OPENAPOC_DATA_ROOT --upstream PATH_TO_PINNED_OPENAPOC_ZIP --history PATH_TO_HISTORICAL_CATALOGS
```

[Авторы, лицензии и закреплённые ссылки на исходники / Credits, licenses and pinned upstream sources](CREDITS.md)

## SHA-256

`OpenApoc_RU_0.3.4_FULL.zip`

```text
4d6dcb9bd78713c97508b8d63aca34282cc86bc30118dadafae2dd4a502f70d1
```

[Файл контрольной суммы / Checksum file](https://github.com/GeroyAnekdotov/OpenApoc-RU/releases/download/v0.3.4/OpenApoc_RU_0.3.4_FULL.zip.sha256)
