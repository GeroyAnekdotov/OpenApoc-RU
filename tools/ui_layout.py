"""Allowlisted form geometry and bitmap-font checks for the in-game UI."""

from copy import deepcopy
import re


# Each change names the control, child element, attribute, baseline and new value.
FORM_GEOMETRY = {
    'data/forms/ufopaedia.form': (
        ('ORG_LABEL_1', 'size', 'height', '15', '20'),
        ('ORG_LABEL_1', 'alignment', 'vertical', 'centre', 'top'),
        ('TEXT_TITLE_DATA', 'size', 'height', '22', '24'),
        ('INFORMATION_PANEL', 'position', 'x', '334', '308'),
        ('INFORMATION_PANEL', 'size', 'width', '284', '310'),
        ('LISTBOX_SHORTCUTS', 'size', 'width', '262', '288'),
        ('SCROLL_LISTPOSITION', 'position', 'x', '266', '292'),
        ('LISTBOX_SHORTCUTS_UP', 'position', 'x', '266', '292'),
        ('LISTBOX_SHORTCUTS_DOWN', 'position', 'x', '266', '292'),
    ),
    'data/forms/ingameoptions.form': (
        ('NOTIFICATIONS_LIST', 'item', 'size', '16', '30'),
    ),
    'data/forms/moreoptions.form': (
        ('CITY_NOTIFICATIONS_LIST', 'item', 'size', '16', '45'),
        ('BATTLE_NOTIFICATIONS_LIST', 'item', 'size', '16', '30'),
        ('CITY_NOTIFICATIONS_LIST', 'position', 'x', '311', '302'),
        ('CITY_NOTIFICATIONS_LIST', 'size', 'width', '240', '281'),
        ('CITY_NOTIFICATIONS_SCROLL', 'position', 'x', '550', '583'),
        ('CITY_NOTIFICATIONS_SCROLL_UP', 'position', 'x', '550', '583'),
        ('CITY_NOTIFICATIONS_SCROLL_DOWN', 'position', 'x', '550', '583'),
        ('TEMPLATES_TOGGLE', 'label/size', 'width', '250', '226'),
    ),
}

RELATIONS = ('allied', 'friendly', 'neutral', 'unfriendly', 'hostile')
OPTION_HEADINGS = {'CITYLIST_NAME': 'Cityscape Options', 'BATTLELIST_NAME': 'Battlescape Options'}


def apply_geometry(root, path, *, reverse=False):
    for control, child, attribute, baseline, updated in FORM_GEOMETRY.get(path, ()):
        node = root.find(f'.//*[@id="{control}"]/{child}')
        old, new = (updated, baseline) if reverse else (baseline, updated)
        if node is None or node.get(attribute) != old:
            raise ValueError(f'Unexpected geometry: {path}/{control}/{child}/@{attribute}')
        node.set(attribute, new)


def replace_option_headings(root, captions, *, reverse=False):
    """Keep the engine-owned labels available for lookup and display static captions beside them."""
    for control, text in captions.items():
        parent = root.find(f'.//label[@id="{control}"]/..')
        original = parent.find(f'label[@id="{control}"]')
        display_id = control + '_RU'
        display = parent.find(f'label[@id="{display_id}"]')
        if reverse:
            if original.get('visible') != 'false' or display is None or display.get('text') != text:
                raise ValueError(f'Unexpected options heading: {control}')
            del original.attrib['visible']
            parent.remove(display)
        else:
            if 'visible' in original.attrib or display is not None:
                raise ValueError(f'Unexpected baseline options heading: {control}')
            display = deepcopy(original)
            display.set('id', display_id)
            display.set('text', text)
            original.set('visible', 'false')
            parent.insert(list(parent).index(original) + 1, display)


def line_widths(text, limit, widths):
    def size(line):
        return sum(widths.get(character, widths[' ']) for character in line)

    result = []
    for line in text.split('\n'):
        if size(line) <= limit:
            result.append(size(line))
            continue
        current = ''
        for word in line.split(' '):
            candidate = current + ' ' + word if current else word
            if size(candidate) < limit:
                current = candidate
                continue
            if current:
                result.append(size(current))
                current = ''
            if size(word) < limit:
                current = word
            else:
                result.append(size(word))
        if current:
            result.append(size(current))
    return result


def rect(node):
    pos, size = node.find('position'), node.find('size')
    return int(pos.get('x')), int(pos.get('y')), int(size.get('width')), int(size.get('height'))


def measure(text, width, height, font):
    widths, line_height = font
    lines = line_widths(text, width, widths)
    return {'text': text, 'box': [width, height], 'line_widths': lines,
            'fits_width': max(lines, default=0) <= width, 'fits_height': len(lines) * line_height <= height}


def audit_ufopaedia(form, fonts, state, entries):
    def control(name):
        return form.find(f'.//*[@id="{name}"]')

    _, _, title_width, title_height = rect(control('TEXT_TITLE_DATA'))
    _, body_y, body_width, body_height = rect(control('TEXT_INFO'))
    _, _, shortcut_width, _ = rect(control('LISTBOX_SHORTCUTS'))
    body_font = fonts['smalfont']
    shortcut_height = body_font[1] + 2  # TextButton created by UfopaediaCategoryView::begin().
    pages = []
    for category in state['ufopaedia'].findall('entry'):
        value = category.find('value')
        records = [(category.findtext('key'), value, False)]
        records.extend((entry.findtext('key'), entry.find('value'), True) for entry in value.findall('entries/entry'))
        for key, page, has_shortcut in records:
            title = page.findtext('title')
            kind = page.findtext('data_type', '') if page.findtext('data_id') else ''
            # Reserve the maximum number of rows that the engine draws per data branch.
            stat_rows = {'Vehicle': 8, 'VehicleEquipment': 10, 'Equipment': 7, 'Facility': 4}.get(kind, 0)
            available = body_height
            if stat_rows:
                _, last_y, _, last_height = rect(control(f'LABEL_{stat_rows}'))
                available -= last_y + 2 * last_height - body_y
            row = {'id': key, 'kind': kind,
                   'title': measure(title, title_width, title_height, fonts['bigfont']),
                   'description': measure(page.findtext('description'), body_width, available, body_font)}
            row['description']['scrolls'] = not row['description']['fits_height']
            if has_shortcut:
                row['shortcut'] = measure(title, shortcut_width, shortcut_height, body_font)
            pages.append(row)

    names = {e.findtext('key'): e.findtext('value/name') for e in state['organisations'].findall('entry')}
    _, y, width, height = rect(control('ORG_LABEL_1'))
    neighbours = [rect(control(f'ORG_{role}_{i}'))[1] for role in ('LABEL', 'VALUE') for i in (2, 3, 4)]
    relations = []
    for org, name in names.items():
        if org in ('ORG_ALIEN', 'ORG_X-COM'):
            continue
        for relation in RELATIONS:
            key = f'{{0}}: {relation} towards: {{1}}'
            text = entries[key].format(name, names['ORG_X-COM'])
            relations.append({'organisation': org, 'relation': relation, **measure(text, width, height, body_font)})

    # Text-valued statistic pairs are the longest rows. Numbers are bounded separately below.
    paired = [('Damage Type', e.findtext('value/name')) for e in state['damage_types'].findall('entry')]
    paired += [('Ammo type', e.findtext('value/name')) for e in state['vehicle_ammo'].findall('entry')]
    paired += [(key, entries['Depends on clip']) for key in ('Power', 'Damage Type', 'Range', 'Fire Rate')]
    left_x, _, left_width, left_height = rect(control('LABEL_1'))
    right_x, _, right_width, right_height = rect(control('VALUE_1'))
    right_edge = right_x + right_width
    for key in ('Constitution', 'Armor', 'Weight', 'Passengers', 'Weapons space', 'Weapons slots',
                'Engine size', 'Equipment space', 'Size', 'Storage', 'Top Speed', 'Power', 'Damage',
                'Accuracy', 'Range', 'Fire Rate', 'Ammo capacity', 'Turn Rate', 'Cargo', 'Max Samples',
                'Jamming', 'Shielding', 'Construction cost', 'Days to build', 'Weekly cost', 'Capacity'):
        # Signed 32-bit values, percentage/currency signs and the fixed m/r/s units fit this sample width.
        paired.append((key, '$-2147483648'))
    pairs = []
    for key, value in paired:
        label = measure(entries[key], left_width, left_height, body_font)
        item = measure(value, right_width, right_height, body_font)
        gap = right_edge - left_x - max(label['line_widths']) - max(item['line_widths'])
        pairs.append({'label': label, 'value': item, 'gap_pixels': gap})
    for row, key, value in ((2, 'Balance', '$-2147483648'), (3, 'Income', '$-2147483648'),
                            (4, 'Alien Infiltration', '100%')):
        left_x, _, left_width, left_height = rect(control(f'ORG_LABEL_{row}'))
        right_x, _, right_width, right_height = rect(control(f'ORG_VALUE_{row}'))
        label = measure(entries[key], left_width, left_height, body_font)
        item = measure(value, right_width, right_height, body_font)
        gap = right_x + right_width - left_x - max(label['line_widths']) - max(item['line_widths'])
        pairs.append({'label': label, 'value': item, 'gap_pixels': gap})
    return {'pages': pages, 'relations': relations, 'relation_gap_pixels': min(neighbours) - y - height,
            'statistic_pairs': pairs}


def audit_settings(forms, sources, locations, fonts):
    options_file = 'framework/options.cpp'
    options = sources[options_file]
    key_at = {int(ref.rsplit(':', 1)[1]): source for source, refs in locations.items()
              for ref in refs if ref.startswith(options_file + ':')}
    descriptions = {}
    for match in re.finditer(r'"((?:OpenApoc\.(?:NewFeature|Mod)|Notifications\.(?:City|Battle)))",\s*"([^"]+)",\s*(tr)\(', options):
        descriptions[match[1], match[2]] = key_at[options.count('\n', 0, match.start(3)) + 1]
    result = {'static_checkboxes': [], 'dynamic_lists': {}, 'headings': []}
    for control in OPTION_HEADINGS:
        label = forms['moreoptions.form'].find(f'.//label[@id="{control}_RU"]')
        _, _, width, height = rect(label)
        result['headings'].append({'control': control, **measure(label.get('text'), width, height, fonts['smalfont'])})
    for name in ('ingameoptions', 'moreoptions'):
        form = forms[name + '.form']
        for checkbox in form.iter('checkbox'):
            label = checkbox.find('label')
            if label is None or not label.get('text'):
                continue
            _, _, parent_width, parent_height = rect(checkbox)
            x, y, width, height = rect(label)
            font = fonts[label.findtext('font')]
            # Wrapping uses the child width; the parent surface can still clip its right edge.
            measured = measure(label.get('text'), width, min(height, parent_height - y), font)
            measured['fits_width'] &= max(measured['line_widths']) <= parent_width - x
            result['static_checkboxes'].append({'form': name, 'control': checkbox.get('id'), **measured})

    lists = (
        ('moreoptions', 'CITY_NOTIFICATIONS_LIST', 'cityscapeList'),
        ('moreoptions', 'BATTLE_NOTIFICATIONS_LIST', 'battlescapeList'),
        ('ingameoptions', 'NOTIFICATIONS_LIST', 'cityNotificationList'),
        ('ingameoptions', 'NOTIFICATIONS_LIST', 'battleNotificationList'),
    )
    for name, control, source_list in lists:
        node = forms[name + '.form'].find(f'.//listbox[@id="{control}"]')
        _, _, width, _ = rect(node)
        height = int(node.find('item').get('size'))
        block = sources[f'game/ui/general/{name}.cpp'].split(source_list + ' = {', 1)[1].split('};', 1)[0]
        rows = []
        for section, option in re.findall(r'\{"([^"]+)", "([^"]+)"\}', block):
            text = descriptions[section, option]
            offset = 65 if option in ('MaxTileRepair', 'SceneryRepairCostFactor') else 24
            measured = measure(text, 216, height, fonts['smalfont'])
            measured['fits_width'] &= max(measured['line_widths']) <= width - offset
            rows.append({'option': f'{section}.{option}', **measured})
        result['dynamic_lists'][source_list] = rows
    return result
