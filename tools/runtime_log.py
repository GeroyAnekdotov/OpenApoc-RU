"""Summarize observed OpenApoc localization evidence in a copied runtime log."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

from build import MOD_MO_PATH, MO_PATH


SIGNALS = {
    'russian_locale': r'Locale info: Name "ru_RU\.UTF-8"',
    'gettext_domain': r'Adding "openapoc" to translation domains',
    'language_search_path': r'Adding "[^"]+/languages" to language path',
    'mainmenu_provider': r'Loading "forms/mainmenu\.form" from "[^"]*[/\\]openapoc_ru[/\\]localized[/\\]forms',
    'language_patch': r'Loading mod language patch "[^"]*[/\\]openapoc_ru[/\\]patch"',
    'difficulty_archive': r'Opened archive "[^"]*[/\\]openapoc_ru[/\\]city[0-4]"',
}
ERROR = re.compile(r'Serialization failed|Failed to load mod language patch|missing glyph|'
                   r'^[WE] .*Lua:|format_error|No break in line|invalid format specifier', re.IGNORECASE)


def analyze(text):
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if 'Setting up locale' in line]
    last_session = lines[starts[-1]:] if starts else lines
    return {'observed': {key: sum(bool(re.search(pattern, line)) for line in last_session)
                         for key, pattern in SIGNALS.items()},
            'last_session_line_count': len(last_session),
            'possible_issues': [line for line in last_session if ERROR.search(line)],
            'dynamic_message_requires_visual_confirmation': True}


def catalog_installation(data_root, archives):
    catalog = data_root / MO_PATH.removeprefix('data/')
    packaged_copy = data_root / 'mods' / MOD_MO_PATH
    active_hash = sha256(catalog.read_bytes()).hexdigest() if catalog.is_file() else None
    copy_hash = sha256(packaged_copy.read_bytes()).hexdigest() if packaged_copy.is_file() else None
    reference_hashes = {}
    for archive in archives:
        with ZipFile(archive) as package:
            name = MO_PATH if MO_PATH in package.namelist() else MOD_MO_PATH
            reference_hashes[archive.name] = sha256(package.read(name)).hexdigest()
    return {
        'active_mo': str(catalog), 'active_sha256': active_hash,
        'manual_copy': str(packaged_copy), 'manual_copy_sha256': copy_hash,
        'archive_catalog_sha256': reference_hashes,
        'active_matches': [name for name, hash_value in reference_hashes.items() if hash_value == active_hash],
        'manual_matches': [name for name, hash_value in reference_hashes.items() if hash_value == copy_hash],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--data-root', type=Path, help='data directory used by the game')
    parser.add_argument('--archive', action='append', type=Path, default=[], help='reference release ZIP (repeatable)')
    args = parser.parse_args()
    if args.archive and args.data_root is None:
        parser.error('--archive requires --data-root')
    findings = analyze(args.log.read_text(encoding='utf-8-sig', errors='replace'))
    if args.data_root:
        findings['catalog_installation'] = catalog_installation(args.data_root, args.archive)
    result = json.dumps(findings, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding='utf-8')
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
