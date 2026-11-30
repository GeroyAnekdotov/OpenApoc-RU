# OpenApoc RU v0.3.4

[Русский](README.md)

A Russian localization for the Windows build of [OpenApoc 20260408](https://github.com/OpenApoc/OpenApoc/releases/tag/20260408). It requires a working OpenApoc installation and a lawful copy of [X-COM: Apocalypse](https://store.steampowered.com/app/7660/XCOM_Apocalypse/) configured in the Launcher.

A free, unofficial fan localization. A working installation of the original X-COM: Apocalypse is required.

This repository documents the project and shares the source files cleared for distribution. The 0.3.4 installer contains translated game descriptions and is currently unavailable for download. [Source and build inputs](BUILD.md)

## Coverage

- Main menu, settings, cityscape and battlescape interfaces.
- UFOpaedia, research, manufacturing, equipment and vehicle names, and most stat labels.
- Gettext messages and date components. Newly generated agent names are transliterated into Russian.
- `v0.3.4` improves the UFOpaedia organisation pages, headings, and shortcut list. It also gives settings rows more room and localizes the cityscape and battlescape headings.

## Installation

1. Extract **`OpenApoc_RU_0.3.4_FULL.zip`** into the OpenApoc root and merge the `data` folder.
2. In the OpenApoc Launcher, enable `openapoc_ru` after `base`.
3. Select Russian (`ru_RU.UTF-8`) and launch the game.

The Russian Gettext catalog is included at the game's language lookup path. [Update, uninstall, and verify SHA-256](INSTALL.md#english)

## Compatibility

`v0.3.4` was play-tested by the user in a new campaign on OpenApoc `20260408`. Test older saves using a copy. Names and descriptions already stored in a save may retain the campaign's previous language. Other mods can conflict when they change the same forms, game-state fields, or Russian Gettext catalog. Load order affects which changes apply.

OpenApoc `20260408` has some fixed English text, including default base names, some UFOpaedia labels and units, and dynamic option descriptions. The engine also fixes some date punctuation. [Engine limitations and source references](ENGINE_LIMITATIONS_EN.md)


## Reporting issues

Open an issue in the OpenApoc-RU repository. Include both version numbers, the affected screen, steps to reproduce, and the expected result. For text clipping, include resolution and UI scale. Redact personal information and local paths from screenshots or log excerpts.

## Credits and license

Thanks to Makus, the Transifex translators, and the OpenApoc developers. See [CREDITS.md](CREDITS.md) for attribution, sources, and the scope of [GNU GPL v3](LICENSE).
