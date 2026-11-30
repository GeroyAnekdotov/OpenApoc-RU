"""Build the Russian localization against a verified OpenApoc source and data pair."""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import difflib
from hashlib import sha256
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from catalog import historical_catalog, mo_bytes, po_bytes, read_po, source_keys, validate_placeholders
from ui_layout import (FORM_GEOMETRY, OPTION_HEADINGS, apply_geometry, audit_settings, audit_ufopaedia, line_widths,
                       replace_option_headings)


PROJECT = Path(__file__).resolve().parents[1]
REFERENCE = PROJECT.parent / '_shared_reference'
MOD = 'openapoc_ru'
MOD_PATH = f'data/mods/{MOD}'
LOCALE = 'ru_RU.UTF-8'
MO_PATH = 'data/languages/ru_RU/LC_MESSAGES/openapoc.mo'
MOD_MO_PATH = f'{MOD}/install/openapoc.mo'
MOD_MO_GUIDE = 'INSTALL_MO_RU.txt'
SOURCE_VERSION = '20260408'
COMMIT = 'ebeefb07f907f7c93bcfdd761c6875d1c6e0465b'
ARCHIVE = 'data/mods/base/base_gamestate'
DIFFICULTY = 'data/mods/base/data/submods/org.openapoc.base/difficulty'
XI = '{http://www.w3.org/2001/XInclude}'
ET.register_namespace('xi', XI[1:-1])
FORM_TEXT = {'label', 'textbutton', 'textedit', 'tooltip'}
STATE_SECTIONS = {
    'agent_equipment': ('name',), 'agent_types': ('name',), 'building_functions': ('name',),
    'damage_types': ('name',), 'facility_types': ('name',), 'organisations': ('name',),
    'research': ('name', 'description'), 'ufopaedia': ('title', 'description'),
    'vehicle_ammo': ('name',), 'vehicle_equipment': ('name',), 'vehicle_types': ('name',),
}
CITY_RELATIVE = 'gamestate/cities/{city}/buildings.xml'
SCRIPT_PATH = f'scripts/org.openapoc.mod.ru/{MOD}.lua'
FONT_SUBSTITUTIONS = str.maketrans({'—': '-', '–': '-', '\xa0': ' '})


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(data):
    return sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))


def baseline_files(root):
    files = {'build-id', 'git-commit', ARCHIVE, 'data/languages/openapoc.pot',
             'data/mods/base/modinfo.xml', 'data/mods/base/data/scripts/org.openapoc.base/onload.lua'}
    files.update(DIFFICULTY + str(index) for index in range(5))
    for pattern in ('data/forms/**/*.form', 'data/fonts/*.font'):
        files.update(path.relative_to(root).as_posix() for path in root.glob(pattern))
    return sorted(files)


def verify_baseline(root, manifest):
    files = set(baseline_files(root))
    if files != set(manifest):
        raise ValueError(f'Baseline file set changed: {sorted(files ^ set(manifest))}')
    for path, expected in sorted(manifest.items()):
        if not (root / path).is_file():
            raise ValueError(f'Baseline file missing: {path}')
        if digest((root / path).read_bytes()) != expected:
            raise ValueError(f'Baseline SHA-256 differs: {path}')
    if (root / 'build-id').read_text().strip() != SOURCE_VERSION or (root / 'git-commit').read_text().strip() != COMMIT:
        raise ValueError('Unsupported OpenApoc release or commit')


def normal(text):
    return ' '.join(text.split())


class Translations:
    def __init__(self, historical, legacy, reviewed, overrides):
        self.historical = historical
        self.legacy = legacy
        self.reviewed = reviewed
        self.overrides = overrides
        self.normalized = defaultdict(set)
        for source, value in historical.items():
            self.normalized[normal(source)].add(value)
        self.rows = []
        self.used_reviewed = set()
        self.used_overrides = set()

    def translate(self, component, location, source, preserve=False):
        row = {'component': component, 'location': location, 'source': source}
        self.rows.append(row)
        if preserve or not any(ch.isalpha() for ch in source):
            row['method'] = 'preserved'
            return source
        if location in self.overrides:
            record = self.overrides[location]
            if record['source'] != source:
                raise ValueError(f'Override source changed: {location}')
            self.used_overrides.add(location)
            method, target = 'override', record['ru']
        elif source in self.reviewed:
            self.used_reviewed.add(source)
            method, target = 'reviewed', self.reviewed[source]
        elif source in self.historical:
            method, target = 'historical-mo-exact', self.historical[source]
        elif source in self.legacy:
            method, target = 'historical-po-exact', self.legacy[source]
        elif len(self.normalized[normal(source)]) == 1:
            method, target = 'historical-mo-whitespace', next(iter(self.normalized[normal(source)]))
        else:
            row['method'] = 'untranslated'
            return source
        if not target.strip():
            raise ValueError(f'Empty translation: {location}')
        printable = target.translate(FONT_SUBSTITUTIONS)
        if printable != target:
            row['bitmap_font_substitution'] = True
        target = printable
        try:
            validate_placeholders(source, target)
        except ValueError as error:
            row.update(method='rejected', candidate=target, reason=str(error))
            return source
        row.update(method=method if target != source else 'preserved', translation=target)
        return target


def to_xml(root):
    ET.indent(root, space='  ')
    result = ET.tostring(root, encoding='utf-8', xml_declaration=True) + b'\n'
    ET.fromstring(result)
    return result


def structural(node):
    return (node.tag, node.attrib, node.text if node.text and node.text.strip() else '',
            node.tail if node.tail and node.tail.strip() else '', [structural(child) for child in node])


def map_entries(node, strict=False):
    entries = {}
    for entry in node.findall('entry'):
        key = entry.findtext('key')
        value = entry.find('value')
        if not key or key in entries or value is None:
            raise ValueError(f'Invalid or duplicate map entry: {node.tag}/{key}')
        if strict and (entry.attrib or [c.tag for c in entry] != ['key', 'value'] or
                       entry[0].attrib or len(entry[0]) or value.attrib):
            raise ValueError(f'Invalid operation in text patch: {node.tag}/{key}')
        entries[key] = value
    return entries


def update_map(base, component, location, fields, translator):
    patch = ET.Element(base.tag)
    expected = deepcopy(base)
    expected_entries = map_entries(expected)
    for key, value in map_entries(base).items():
        output = ET.Element('value')
        expected_value = expected_entries[key]
        for field in fields:
            source = value.findtext(field)
            if not source or not source.strip():
                continue
            preserve = component == 'vehicle_types' and 'Construction' in source
            localized = translator.translate(component, f'{location}/{key}/{field}', source, preserve)
            if localized != source:
                ET.SubElement(output, field).text = localized
                expected_value.find(field).text = localized
        entries = value.find('entries') if component == 'ufopaedia' else None
        if entries is not None:
            child, expected_child = update_map(entries, component, f'{location}/{key}/entries', fields, translator)
            if len(child):
                output.append(child)
                expected_value.remove(expected_value.find('entries'))
                # Keep the exact order used by the baseline.
                expected_value.insert(list(value).index(entries), expected_child)
        if len(output):
            entry = ET.SubElement(patch, 'entry')
            ET.SubElement(entry, 'key').text = key
            entry.append(output)
    return patch, expected


def apply_map(base, patch, allowed):
    """Model the existing-map/optional-node branches in the OpenApoc serializer."""
    if base.tag != patch.tag or patch.attrib or any(child.tag != 'entry' for child in patch):
        raise ValueError(f'Unexpected map patch: {patch.tag}')
    existing = map_entries(base)
    for key, value in map_entries(patch, strict=True).items():
        if key not in existing:
            raise ValueError(f'Patch creates an object: {patch.tag}/{key}')
        if len({field.tag for field in value}) != len(value):
            raise ValueError(f'Patch repeats a field: {patch.tag}/{key}')
        current = existing[key]
        for field in value:
            original = current.find(field.tag)
            if original is None or field.attrib:
                raise ValueError(f'Patch creates or changes structure: {patch.tag}/{key}/{field.tag}')
            if field.tag == 'entries' and allowed == ('title', 'description'):
                apply_map(original, field, allowed)
            elif field.tag in allowed and not len(field) and not len(original):
                original.text = field.text
            else:
                raise ValueError(f'Patch modifies non-text data: {patch.tag}/{key}/{field.tag}')


def state_patch(baseline, component, fields, translator):
    base = ET.fromstring(baseline)
    target = base.find('topics') if component == 'research' else base
    patch, expected = update_map(target, component, component, fields, translator)
    simulated = deepcopy(target)
    parsed = ET.fromstring(to_xml(deepcopy(patch)))
    apply_map(simulated, parsed, fields)
    if structural(simulated) != structural(expected):
        raise ValueError(f'Effective GameState comparison failed: {component}')
    if component == 'research':
        wrapper = ET.Element('research')
        if len(patch):
            wrapper.append(patch)
        patch = wrapper
    return patch, expected


def agent_name_patch(baseline, names, rows):
    """Replace the generator pools in place without changing order or cardinality."""
    root = ET.fromstring(baseline)
    first = map_entries(root.find('first_names'))
    pools = {**first, 'second_names': root.find('second_names')}
    if root.tag != 'agent_generator' or set(pools) != set(names):
        raise ValueError('Agent name pools differ from the supported baseline')
    for group, node in pools.items():
        source = [entry.text for entry in node]
        mapping = names[group]
        if (any(entry.tag != 'entry' or len(entry) or entry.attrib for entry in node) or
                len(source) != len(mapping) or set(source) != set(mapping)):
            raise ValueError(f'Agent name list changed: {group}')
        targets = [mapping[name] for name in source]
        if len(set(targets)) != len(targets) or any(not re.fullmatch(r'[А-Яа-яЁё]+', name) for name in targets):
            raise ValueError(f'Invalid transliterated names: {group}')
        node.set('op', 'delete')
        for index, (entry, target) in enumerate(zip(node, targets, strict=True)):
            rows.append({'component': 'agent_generator', 'location': f'agent_generator/{group}/{index}',
                         'source': entry.text, 'translation': target, 'method': 'reviewed'})
            entry.text = target
    return root


def city_patch(baseline, city, component, translator):
    patch, _ = state_patch(baseline, component, ('name',), translator)
    if not len(patch):
        return {}
    city_index = ET.Element('cities')
    entry = ET.SubElement(city_index, 'entry')
    ET.SubElement(entry, 'key').text = city
    ET.SubElement(entry, XI + 'include', {'href': city + '.xml'})
    city_section = ET.Element(city)
    ET.SubElement(city_section, XI + 'include', {'href': 'buildings.xml'})
    return {'gamestate/cities.xml': to_xml(city_index), f'gamestate/cities/{city}.xml': to_xml(city_section),
            CITY_RELATIVE.format(city=city): to_xml(patch)}


def patch_root(sections):
    root = ET.Element('gamestate')
    for section in sorted(sections):
        ET.SubElement(root, XI + 'include', {'href': section})
    return to_xml(root)


def check_name_dependencies(original_equipment, original_research, equipment, research):
    before = map_entries(original_research.find('topics'))
    after = map_entries(research)
    before_equipment = map_entries(original_equipment)
    for key, value in map_entries(equipment).items():
        old = before_equipment[key]
        for topic in old.findall('./research_dependency/topics/entry'):
            topic_id = topic.text
            if topic_id not in before:
                raise ValueError(f'Unknown dependency: {key}/{topic_id}')
            matched = old.findtext('name') == before[topic_id].findtext('name')
            localized_match = value.findtext('name') == after[topic_id].findtext('name')
            if matched != localized_match:
                raise ValueError(f'Localization changes research name equality: {key}/{topic_id}')


def glyphs(root, metrics):
    result = {}
    for path in root.glob('data/fonts/*.font'):
        font = ET.parse(path).find('apocfont')
        name = font.attrib['name']
        widths = metrics[name]['widths']
        alphabet = {e.attrib['string'] for e in font.findall('glyph')} | {' '}
        if set(widths) != alphabet:
            raise ValueError(f'Bitmap font metrics differ from pinned font: {name}')
        result[name] = (widths, int(font.attrib['height']))
    return result


def audit_dynamic_layout(rows, root, fonts):
    """Measure resolved object titles in the same controls used by the engine."""
    contexts = {
        'agent_equipment': ('sheet_agent_item.form', 'ITEM_NAME'),
        'vehicle_types': ('sheet_vehicle_item.form', 'ITEM_NAME'),
        'vehicle_equipment': ('sheet_vehicle_item.form', 'ITEM_NAME'),
        'vehicle_ammo': ('sheet_vehicle_item.form', 'ITEM_NAME'),
    }
    site = {}
    for form, control in set(contexts.values()) | {('ufopaedia.form', 'TEXT_TITLE_DATA')}:
        label = ET.parse(root / 'data/forms' / form).find(f'.//label[@id="{control}"]')
        size = label.find('size')
        site[form, control] = (int(size.get('width')), int(size.get('height')), label.findtext('font'))
    results = []
    for row in rows:
        component = row['component']
        if row['location'].endswith('/name') and component in contexts:
            form, control = contexts[component]
        elif component == 'ufopaedia' and row['location'].endswith('/title'):
            form, control = 'ufopaedia.form', 'TEXT_TITLE_DATA'
        else:
            continue
        width, height, font = site[form, control]
        widths, line_height = fonts[font]
        text = row.get('translation', row['source'])
        lines = line_widths(text, width, widths)
        if len(lines) > 1 or max(lines, default=0) > width:
            results.append({'location': row['location'], 'form': form, 'control': control,
                            'text': text, 'font': font, 'box': [width, height], 'line_height': line_height,
                            'line_widths': lines, 'source_line_widths': line_widths(row['source'], width, widths),
                            'agent_sheet_wraps_two_lines_at_runtime': component == 'agent_equipment'})
    return results


def runtime_source_gaps(archive, locations):
    prefix = f'OpenApoc-{COMMIT}/'
    options_path = 'framework/options.cpp'
    options = archive.read(prefix + options_path).decode('utf-8')
    option_keys = {int(location.rsplit(':', 1)[1]): key for key, refs in locations.items()
                   for location in refs if location.startswith(options_path + ':')}
    notifications = []
    for match in re.finditer(r'"(Notifications\.(?:City|Battle))",\s*"([^"]+)",\s*(tr)\(', options):
        line = options.count('\n', 0, match.start(3)) + 1
        notifications.append({'msgid': option_keys[line], 'option': f'{match[1]}.{match[2]}',
                              'source': f'{options_path}:{line}', 'reason': 'translated_before_framework_locale'})
    direct_output = {
        'game/state/gamestate.cpp': ('base->name = "Base "',),
        'game/ui/city/basebuyscreen.cpp': ('base->name = "Base "',),
        'game/ui/ufopaedia/ufopaediacategoryview.cpp': ('setText("Range")', 'setText("Fire Rate")', '"{0}m"', '"{0:.2f} r/s"'),
        'game/ui/general/savemenu.cpp': ('setText("Day "',),
        'game/ui/battle/battlebriefing.cpp': ('Here be briefing text',),
        'game/state/gametime.cpp': ('"%A, %E %B, %Y"', '"%E %B, %Y"'),
    }
    literals = []
    for path, patterns in direct_output.items():
        source = archive.read(prefix + path).decode('utf-8')
        for line, text in enumerate(source.splitlines(), 1):
            for pattern in patterns:
                if pattern in text:
                    literals.append({'fragment': pattern, 'source': f'{path}:{line}',
                                     'reason': 'direct_engine_literal'})
    return {'notification_labels': notifications, 'direct_output': literals}


def form_patch(root, relative, translator, fonts, layout):
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    base = ET.parse(root / relative, parser=parser).getroot()
    output = deepcopy(base)
    apply_geometry(output, relative)
    changed = relative in FORM_GEOMETRY
    for index, (old, new) in enumerate(zip(base.iter(), output.iter())):
        source = old.get('text')
        if old.tag not in FORM_TEXT or not source or not source.strip():
            continue
        location = f'{relative}/{old.get("id", old.tag)}#{index}'
        component = 'forms/' + (relative.split('/')[2] if len(relative.split('/')) > 3 else 'general')
        target = translator.translate(component, location, source)
        if target == source:
            continue
        changed = True
        new.set('text', target)
        font = old.get('font') or old.findtext('font')
        size = new.find('size')
        if font in fonts:
            widths, height = fonts[font]
            missing = sorted(set(target) - widths.keys() - {'\n', '\t', '\r'})
            if missing:
                layout.append({'location': location, 'reason': 'missing-glyph', 'characters': missing, 'font': font})
            if size is not None and size.get('width', '').isdigit() and size.get('height', '').isdigit():
                limit = int(size.get('width'))
                height_limit = int(size.get('height'))
                before = line_widths(source, limit, widths)
                after = line_widths(target, limit, widths)
                if limit and height_limit and (max(after, default=0) > limit or len(after) * height > height_limit):
                    layout.append({'location': location, 'reason': 'review-fit', 'font': font,
                                   'text': target, 'box': [limit, height_limit], 'line_widths': after,
                                   'source_line_widths': before, 'line_height': height})
    if not changed:
        return None
    captions = {}
    if relative == 'data/forms/moreoptions.form':
        captions = {control: translator.translate('forms/general', f'{relative}/{control}_RU', source)
                    for control, source in OPTION_HEADINGS.items()}
        replace_option_headings(output, captions)
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    encoded = to_xml(output)
    checked = ET.fromstring(encoded, parser=parser)
    replace_option_headings(checked, captions, reverse=True)
    apply_geometry(checked, relative, reverse=True)
    for old, new in zip(base.iter(), checked.iter(), strict=True):
        if old.tag in FORM_TEXT and 'text' in old.attrib:
            new.set('text', old.attrib['text'])
    if structural(base) != structural(checked):
        raise ValueError(f'Non-text form data changed: {relative}')
    return encoded


def modinfo(version, has_cities):
    root = ET.Element('openapoc_modinfo')
    fields = {'name': 'OpenApoc — русский язык', 'author': 'Makus, Transifex contributors, OpenApoc RU Project',
              'version': version, 'description': 'Русская локализация для OpenApoc 20260408',
              'id': 'org.openapoc.mod.ru'}
    if has_cities:
        fields.update(datapath='data', modloadscript=SCRIPT_PATH)
    for name, value in fields.items():
        ET.SubElement(root, name).text = value
    ET.SubElement(ET.SubElement(root, 'requires'), 'entry').text = 'org.openapoc.base'
    ET.SubElement(ET.SubElement(root, 'conflicts'), 'entry').text = 'org.openapoc.mod.ru_prototype'
    language = ET.SubElement(ET.SubElement(root, 'languages'), 'entry')
    ET.SubElement(language, 'ID').text = LOCALE
    ET.SubElement(language, 'patch').text = 'patch'
    ET.SubElement(language, 'data').text = 'localized'
    return to_xml(root)


def zip_bytes(files):
    memory = BytesIO()
    with ZipFile(memory, 'w', compresslevel=9) as archive:
        for name, content in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 0
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)
    return memory.getvalue()


def verify_package(data, expected, mod_root, additional):
    with ZipFile(BytesIO(data)) as archive:
        if archive.testzip() or archive.namelist() != sorted(expected):
            raise ValueError('ZIP CRC check or member list failed')
        if any(archive.read(name) != value for name, value in expected.items()):
            raise ValueError('ZIP payload check failed')
    modinfo_path = f'{mod_root}/modinfo.xml'
    required = {modinfo_path, f'{mod_root}/patch/gamestate.xml', *additional}
    if missing := required - set(expected):
        raise ValueError(f'Missing required payload: {sorted(missing)}')
    if ET.fromstring(expected[modinfo_path]).tag != 'openapoc_modinfo':
        raise ValueError(f'Invalid modinfo root: {modinfo_path}')
    for name, value in expected.items():
        if ('\\' in name or any(part in {'', '.', '..'} for part in name.split('/')) or
                (name not in additional and not name.startswith(mod_root + '/'))):
            raise ValueError(f'Unexpected package member: {name}')
        if name != modinfo_path and name.endswith(('.xml', '.form')):
            ET.fromstring(value)


def build(root, upstream, history, output, version, package_dir):
    pins = read_json(PROJECT / 'baseline.json')
    verify_baseline(root, pins['files'])
    logging.info('Verified baseline %s (%s), %s files', SOURCE_VERSION, COMMIT, len(pins['files']))
    upstream_bytes = upstream.read_bytes()
    if digest(upstream_bytes) != pins['source_sha256']:
        raise ValueError('Upstream source SHA-256 differs')
    with ZipFile(BytesIO(upstream_bytes)) as archive:
        locations = source_keys(archive)
        runtime_gaps = runtime_source_gaps(archive, locations)
        source_paths = ('framework/options.cpp', 'game/ui/general/moreoptions.cpp', 'game/ui/general/ingameoptions.cpp')
        ui_sources = {path: archive.read(f'OpenApoc-{COMMIT}/{path}').decode('utf-8') for path in source_paths}
    old_data = (history / 'ufo_string.mo').read_bytes()
    if digest(old_data) != pins['historical_sha256']:
        raise ValueError('Historical MO SHA-256 differs')
    metadata, count, historical = historical_catalog(old_data)
    if count != 2521 or metadata['language'] != 'ru_RU':
        raise ValueError('Unexpected historical gettext metadata')
    legacy = {}
    for name, expected in pins['historical_po'].items():
        data = (history / name).read_bytes()
        if digest(data) != expected:
            raise ValueError(f'Historical PO SHA-256 differs: {name}')
        for key, value in read_po(data.decode('utf-8-sig'), skip_fuzzy=True).items():
            if key and value and key not in legacy:
                legacy[key] = value
    logging.info('Loaded %s historical MO entries, %s historical PO keys', count, len(legacy))
    translator = Translations(historical, legacy, read_json(PROJECT / 'translations/reviewed.json'),
                              read_json(PROJECT / 'translations/overrides.json'))
    templates = read_po((root / 'data/languages/openapoc.pot').read_text(encoding='utf-8'))
    keys = set(locations) - {''}
    entries = {}
    for key in sorted(keys):
        target = translator.translate('gettext', 'gettext/' + key, key)
        entries[key] = target if target != key else ''
    files = {}
    layout = []
    metrics_path = PROJECT / 'font_metrics.json'
    if digest(metrics_path.read_bytes()) != pins['font_metrics_sha256']:
        raise ValueError('Bitmap font metrics SHA-256 differs')
    fonts = glyphs(root, read_json(metrics_path))
    form_paths = [path for path in pins['files'] if path.endswith('.form')]
    for relative in sorted(form_paths):
        result = form_patch(root, relative, translator, fonts, layout)
        if result is not None:
            files[f'{MOD_PATH}/localized/{relative.removeprefix("data/")}'] = result
    main_sections = []
    with ZipFile(root / ARCHIVE) as baseline:
        generator_section = 'agent_generator.xml'
        generator_patch = agent_name_patch(baseline.read(f'gamestate/{generator_section}'),
                                          read_json(PROJECT / 'translations/agent_names.json'), translator.rows)
        main_sections.append(generator_section)
        files[f'{MOD_PATH}/patch/gamestate/{generator_section}'] = to_xml(generator_patch)
        state = {}
        for component, fields in STATE_SECTIONS.items():
            raw = baseline.read(f'gamestate/{component}.xml')
            patch, state[component] = state_patch(raw, component, fields, translator)
            if len(patch):
                main_sections.append(f'{component}.xml')
                files[f'{MOD_PATH}/patch/gamestate/{component}.xml'] = to_xml(patch)
        check_name_dependencies(ET.fromstring(baseline.read('gamestate/agent_equipment.xml')),
                                ET.fromstring(baseline.read('gamestate/research.xml')),
                                state['agent_equipment'], state['research'])
        city = 'CITYMAP_ALIEN'
        patches = city_patch(baseline.read(CITY_RELATIVE.format(city=city)), city, 'alien_buildings', translator)
        if patches:
            main_sections.append('cities.xml')
            files.update((f'{MOD_PATH}/patch/{name}', data) for name, data in patches.items())
    files[f'{MOD_PATH}/patch/gamestate.xml'] = patch_root(main_sections)
    has_cities = False
    for index in range(5):
        with ZipFile(root / (DIFFICULTY + str(index))) as baseline:
            city = 'CITYMAP_HUMAN'
            patches = city_patch(baseline.read(CITY_RELATIVE.format(city=city)), city,
                                 f'human_buildings/{index}', translator)
        patches['gamestate.xml'] = patch_root(['cities.xml'] if patches else [])
        has_cities |= len(patches) > 1
        files[f'{MOD_PATH}/localized/openapoc_ru/city{index}'] = zip_bytes(patches)
    if has_cities:
        files[f'{MOD_PATH}/data/{SCRIPT_PATH}'] = (PROJECT / 'runtime/city_names.lua').read_bytes()
    files[f'{MOD_PATH}/modinfo.xml'] = modinfo(version, has_cities)
    files[MO_PATH] = mo_bytes(entries, version)
    write(output / 'catalog/openapoc_ru_RU.po', po_bytes(entries, version, locations))
    write(output / 'catalog/openapoc.mo', files[MO_PATH])
    for relative, content in files.items():
        write(output / 'runtime' / relative, content)
    common_alphabet = set.intersection(*(set(widths) for widths, _ in fonts.values()))
    for row in translator.rows:
        if row['method'] in {'untranslated', 'rejected', 'preserved'} or row['component'].startswith('forms/'):
            continue
        missing = sorted(set(row['translation']) - common_alphabet - {'\n', '\t', '\r'})
        if missing:
            layout.append({'location': row['location'], 'reason': 'missing-glyph', 'characters': missing})
    if stale := set(translator.overrides) - translator.used_overrides:
        raise ValueError(f'Unused translation overrides: {sorted(stale)}')
    report(output / 'reports', translator, layout, files, metadata, count, keys, locations, templates, form_paths)
    write(output / 'reports/dynamic_layout.json', json_text(audit_dynamic_layout(translator.rows, root, fonts)))
    write(output / 'reports/runtime_gaps.json', json_text(runtime_gaps))
    ui_forms = {Path(path).name: ET.fromstring(files[f'{MOD_PATH}/localized/{path.removeprefix("data/")}'])
                for path in FORM_GEOMETRY}
    targets = {key: translated or key for key, translated in entries.items()}
    write(output / 'reports/ui_layout.json', json_text({
        'ufopaedia': audit_ufopaedia(ui_forms['ufopaedia.form'], fonts, state, targets),
        'settings': audit_settings(ui_forms, ui_sources, locations, fonts),
    }))
    if package_dir is not None:
        mod_guide_path = f'{MOD}/install/{MOD_MO_GUIDE}'
        mod_files = {name.removeprefix('data/mods/'): data for name, data in files.items() if name != MO_PATH}
        mod_files[MOD_MO_PATH] = files[MO_PATH]
        mod_files[mod_guide_path] = (PROJECT / 'docs' / MOD_MO_GUIDE).read_bytes()
        for kind, payload, mod_root, additional in (
            ('FULL', files, MOD_PATH, {MO_PATH}),
            ('MOD', mod_files, MOD, {MOD_MO_PATH, mod_guide_path}),
        ):
            packaged = zip_bytes(payload)
            verify_package(packaged, payload, mod_root, additional)
            target = package_dir / f'OpenApoc_RU_{version}_{kind}.zip'
            retain_release_file(target, packaged)
            retain_release_file(target.with_suffix('.zip.sha256'), f'{digest(packaged)}  {target.name}\n'.encode('ascii'))
            logging.info('Verified package CRC and SHA-256: %s', target.name)


def retain_release_file(target, payload):
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(payload)
    try:
        try:
            os.link(temporary, target)
        except FileExistsError:
            if target.read_bytes() != payload:
                raise ValueError(f'Existing release differs: {target.name}; increment VERSION') from None
    finally:
        temporary.unlink()


def report(directory, translator, layout, files, metadata, count, keys, locations, templates, form_paths):
    coverage = defaultdict(Counter)
    for row in translator.rows:
        coverage[row['component']][row['method']] += 1
    for method in ('untranslated', 'rejected', 'preserved'):
        write(directory / f'{method}.json', json_text([r for r in translator.rows if r['method'] == method]))
    write(directory / 'coverage.json', json_text(coverage))
    write(directory / 'translations.json', json_text(translator.rows))
    write(directory / 'layout.json', json_text(layout))
    write(directory / 'manifest.json', json_text({name: digest(data) for name, data in files.items()}))
    write(directory / 'inputs.json', json_text({'baseline': SOURCE_VERSION, 'commit': COMMIT,
          'verified_historical_entries': count, 'historical_metadata': metadata,
          'form_count': len(form_paths), 'gettext_keys': len(keys), 'gettext_source_keys': len(locations),
          'pot_only_keys': sorted(templates.keys() - locations.keys() - {''}),
          'source_only_keys': sorted(locations.keys() - templates.keys())}))
    for component, methods in coverage.items():
        logging.info('%s %s', component, dict(methods))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=REFERENCE / 'vanilla' / SOURCE_VERSION)
    parser.add_argument('--upstream', type=Path, default=REFERENCE / 'upstream' / f'OpenApoc-{COMMIT}.zip')
    parser.add_argument('--history', type=Path, default=REFERENCE / 'localization/historical')
    parser.add_argument('--output', type=Path, default=PROJECT / 'build')
    parser.add_argument('--package', action='store_true', help='write the FULL and MOD ZIPs to the distribution directory')
    parser.add_argument('--dist', type=Path, default=PROJECT / 'dist')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s', handlers=[
        logging.FileHandler(args.output / 'build.log', mode='w', encoding='utf-8'), logging.StreamHandler()])
    version = (PROJECT / 'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        parser.error('invalid VERSION')
    try:
        build(args.baseline, args.upstream, args.history, args.output, version, args.dist if args.package else None)
    except (OSError, ValueError, KeyError, BadZipFile, ET.ParseError) as error:
        logging.error('%s', error)
        write(args.output / 'reports/status.json', json_text({'result': 'failed', 'reason': str(error)}))
        return 1
    write(args.output / 'reports/status.json', json_text({'result': 'verified', 'version': version}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
