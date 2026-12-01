"""Port the reviewed 0.3.4 translations to the 20260916 OpenApoc data layout."""

import argparse
from copy import deepcopy
from gettext import GNUTranslations
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from build import patch_root, retain_release_file, to_xml, verify_package, zip_bytes
from catalog import mo_bytes, read_po, validate_placeholders


RELEASE = '20260916'
COMMIT = 'd06cc102905e35d0e703d2d25204fd4ab2795e12'
SOURCE_SHA = 'e9a37d70fb90658d073c144e287ab299beb332c4e967745e306445bb5790c817'
RU_SHA = '4d6dcb9bd78713c97508b8d63aca34282cc86bc30118dadafae2dd4a502f70d1'
MOD = 'data/mods/openapoc_ru'
BASE = f'OpenApoc-{RELEASE}/data/mods/base'
MO = 'data/languages/ru_RU/LC_MESSAGES/openapoc.mo'
SUBMOD = 'submods/org.openapoc.mod.ru/city'


def open_verified(path, expected):
    """Open a release archive only if it matches its pinned SHA-256."""
    payload = path.read_bytes()
    if sha256(payload).hexdigest() != expected:
        raise ValueError(f'Unexpected SHA-256 for {path.name}')
    return ZipFile(BytesIO(payload))


def adapt_equipment_form(original, localized):
    """Copy the new inventory control and bindings while preserving translated text."""
    source, target = ET.fromstring(original), ET.fromstring(localized)
    parent = target.find(".//graphicbutton[@id='BUTTON_LEFT']/..")
    left = parent.find("graphicbutton[@id='BUTTON_LEFT']")
    position = list(parent).index(left)
    parent.insert(position, deepcopy(source.find(".//scroll[@id='INVENTORY_SCROLLBAR']")))
    for button_id, attribute in [('BUTTON_LEFT', 'scrollprev'), ('BUTTON_RIGHT', 'scrollnext')]:
        path = f".//graphicbutton[@id='{button_id}']"
        target.find(path).set(attribute, source.find(path).attrib[attribute])
    return to_xml(target)


def validate_keys(patch, baseline):
    """Reject translated object keys that the new baseline does not provide."""
    current = {node.findtext('key') for node in baseline.findall('entry')}
    keys = [node.findtext('key') for node in patch.findall('entry')]
    if len(set(keys)) != len(keys) or set(keys) - current:
        raise ValueError(f'{patch.tag} keys changed: {sorted(set(keys) - current)}')


def city_patch(legacy, baseline):
    """Move translated building names from the old city map to the global building map."""
    buildings = ET.fromstring(legacy)
    validate_keys(buildings, ET.fromstring(baseline))
    return to_xml(buildings)


def paedia_patches(legacy, baseline):
    """Split translated category and article text into the two current state maps."""
    categories = ET.fromstring(legacy)
    entries = ET.Element('ufopaedia_entries')
    for category in categories.findall('entry/value'):
        translated_entries = category.find('entries')
        if translated_entries is not None:
            entries.extend(translated_entries)
            category.remove(translated_entries)
    validate_keys(categories, ET.fromstring(baseline.read('gamestate/ufopaedia.xml')))
    validate_keys(entries, ET.fromstring(baseline.read('gamestate/ufopaedia_entries.xml')))
    return to_xml(categories), to_xml(entries)


def pinned_package(old, engine, catalog, version):
    """Build the new language overlays from the two input releases."""
    if engine.read(f'OpenApoc-{RELEASE}/git-commit').decode().strip() != COMMIT:
        raise ValueError('The engine commit does not match the supported release')
    legacy = {name: old.read(name) for name in old.namelist()}
    patch = f'{MOD}/patch'
    files = {name: value for name, value in legacy.items()
             if not any(fragment in name for fragment in
                        ('/data/scripts/', '/localized/openapoc_ru/city', '/patch/gamestate/cities'))}
    form = 'forms/aequipscreen.form'
    translated_form = f'{MOD}/localized/{form}'
    files[translated_form] = adapt_equipment_form(
        engine.read(f'OpenApoc-{RELEASE}/data/{form}'), legacy[translated_form])
    with ZipFile(BytesIO(engine.read(f'{BASE}/base_gamestate'))) as baseline:
        alien_names = legacy[f'{patch}/gamestate/cities/CITYMAP_ALIEN/buildings.xml']
        files[f'{patch}/gamestate/buildings.xml'] = city_patch(
            alien_names, baseline.read('gamestate/buildings.xml'))
        categories = f'{patch}/gamestate/ufopaedia.xml'
        files[categories], files[f'{patch}/gamestate/ufopaedia_entries.xml'] = paedia_patches(
            legacy[categories], baseline)
        for name, content in files.items():
            if not name.startswith(f'{patch}/gamestate/'):
                continue
            section = name.removeprefix(patch + '/')
            candidate = ET.fromstring(content)
            original = ET.fromstring(baseline.read(section))
            if candidate.tag != original.tag:
                raise ValueError(f'Unexpected state section {name}')
            validate_keys(candidate.find('topics') if candidate.tag == 'research' else candidate,
                          original.find('topics') if original.tag == 'research' else original)
    includes = sorted(name.removeprefix(f'{patch}/gamestate/') for name in files
                      if name.startswith(f'{patch}/gamestate/'))
    files[f'{patch}/gamestate.xml'] = patch_root(includes)

    metadata = ET.fromstring(legacy[f'{MOD}/modinfo.xml'])
    metadata.remove(metadata.find('modloadscript'))
    metadata.find('version').text = version
    metadata.find('description').text = f'Русская локализация для OpenApoc {RELEASE}'
    # Each difficulty gets a language-specific overlay at the same virtual path.
    # The unlocalized empty archive lets English load even when the mod is enabled.
    submods = ET.SubElement(metadata, 'difficulty_submods')
    empty = zip_bytes({'gamestate.xml': patch_root([])})
    for level in range(5):
        path = f'{SUBMOD}{level}'
        ET.SubElement(submods, 'entry', {'difficulty': str(level)}).text = path
        files[f'{MOD}/data/{path}'] = empty
        with ZipFile(BytesIO(legacy[f'{MOD}/localized/openapoc_ru/city{level}'])) as old_city:
            translated = old_city.read('gamestate/cities/CITYMAP_HUMAN/buildings.xml')
        source = f'{BASE}/data/submods/org.openapoc.base/difficulty{level}'
        with ZipFile(BytesIO(engine.read(source))) as new_city:
            buildings = city_patch(translated, new_city.read('gamestate/buildings.xml'))
        files[f'{MOD}/localized/{path}'] = zip_bytes({
            'gamestate.xml': patch_root(['buildings.xml']), 'gamestate/buildings.xml': buildings,
        })
    files[f'{MOD}/modinfo.xml'] = to_xml(metadata)

    if catalog is not None:
        # GNUTranslations exposes entries by key. The 0.3.4 catalog uses singular forms only.
        messages = GNUTranslations(BytesIO(legacy[MO]))._catalog.copy()
        messages.pop('')
        for key, value in read_po(catalog.read_text(encoding='utf-8'), skip_fuzzy=True).items():
            if key and value:
                validate_placeholders(key, value)
                messages.setdefault(key, value)
        files[MO] = mo_bytes(messages, version)
    return files


def main():
    """Verify inputs and produce the FULL and MOD archives in a separate directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-full', type=Path, required=True)
    parser.add_argument('--engine-zip', type=Path, required=True)
    parser.add_argument('--feature-po', type=Path)
    parser.add_argument('--dist', type=Path, required=True)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    version = (project / 'VERSION_20260916').read_text(encoding='ascii').strip()
    with open_verified(args.previous_full, RU_SHA) as old, open_verified(args.engine_zip, SOURCE_SHA) as engine:
        full = pinned_package(old, engine, args.feature_po, version)
    guide = 'openapoc_ru/install/INSTALL_MO_RU.txt'
    mod_catalog = 'openapoc_ru/install/openapoc.mo'
    mod = {name.removeprefix('data/mods/'): value for name, value in full.items() if name != MO}
    mod[mod_catalog] = full[MO]
    mod[guide] = (project / 'docs/INSTALL_MO_20260916.txt').read_bytes()
    for kind, members, root, extra in [('FULL', full, MOD, {MO}), ('MOD', mod, 'openapoc_ru', {guide, mod_catalog})]:
        payload = zip_bytes(members)
        verify_package(payload, members, root, extra)
        path = args.dist / f'OpenApoc_RU_{version}_{kind}.zip'
        retain_release_file(path, payload)
        retain_release_file(path.with_suffix('.zip.sha256'), f'{sha256(payload).hexdigest()}  {path.name}\n'.encode('ascii'))
        print(path)


if __name__ == '__main__':
    main()
