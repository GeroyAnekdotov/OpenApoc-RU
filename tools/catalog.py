"""Extract active gettext keys and produce portable UTF-8 catalogs."""

import ast
from collections import Counter
import gettext
from io import BytesIO
import json
import re
import string
import struct


HEADER = ('Project-Id-Version: OpenApoc RU {version}\n'
          'Language: ru_RU\n'
          'MIME-Version: 1.0\n'
          'Content-Type: text/plain; charset=UTF-8\n'
          'Content-Transfer-Encoding: 8bit\n')
CPP_TOKENS = re.compile(
    r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'
    r"'(?:\\.|[^'\\])*'|[A-Za-z_]\w*|[^\s]", re.ASCII)
PROGRAM_DIRS = {'game', 'forms', 'framework', 'library'}
PRINTF = re.compile(r'%(?:(\d+)\$)?([-+ #0\x27]*)(\*|\d*)(?:\.(\*|\d*))?'
                    r'(hh|ll|[hljztL])?([diuoxXfFeEgGaAcspn%])')


def read_po(text, *, skip_fuzzy=False):
    """Read the singular entries used by the OpenApoc catalogs."""
    entries = {}
    for block in re.split(r'\n\s*\n', text):
        if skip_fuzzy and re.search(r'^#,.*\bfuzzy\b', block, re.MULTILINE):
            continue
        fields = {}
        field = None
        for line in block.splitlines():
            match = re.fullmatch(r'(msgid|msgstr|msgctxt|msgid_plural|msgstr\[\d+]) (".*")', line)
            if match:
                field = match[1]
                fields[field] = ast.literal_eval(match[2])
            elif line.startswith('"') and field:
                fields[field] += ast.literal_eval(line)
        if 'msgid' in fields and 'msgstr' in fields and 'msgctxt' not in fields:
            if fields['msgid'] in entries:
                raise ValueError(f'Duplicate PO msgid: {fields["msgid"]!r}')
            entries[fields['msgid']] = fields['msgstr']
    return entries


def historical_catalog(data):
    catalog = gettext.GNUTranslations(BytesIO(data))
    count = len(catalog._catalog)
    entries = {key: value for key, value in catalog._catalog.items() if isinstance(key, str) and key}
    return catalog.info(), count, entries


def source_keys(archive):
    locations = {}
    for path in sorted(archive.namelist()):
        parts = path.split('/', 2)
        if len(parts) != 3 or parts[1] not in PROGRAM_DIRS or not path.endswith('.cpp'):
            continue
        source = archive.read(path).decode('utf-8-sig')
        tokens = [match for match in CPP_TOKENS.finditer(source)
                  if not match[0].startswith(('//', '/*'))]
        for index, token in enumerate(tokens[:-3]):
            if token[0] != 'tr' or tokens[index + 1][0] != '(':
                continue
            cursor = index + 2
            literals = []
            while cursor < len(tokens) and tokens[cursor][0].startswith('"'):
                literals.append(ast.literal_eval(tokens[cursor][0]))
                cursor += 1
            if literals and tokens[cursor][0] in (')', ','):
                key = ''.join(literals)
                line = source.count('\n', 0, token.start()) + 1
                locations.setdefault(key, []).append(f'{parts[1]}/{parts[2]}:{line}')
    return locations


def fmt_tokens(text):
    parts = list(string.Formatter().parse(text))
    fields = []
    automatic = 0
    explicit = False
    for literal, field, spec, conversion in parts:
        if field is None:
            continue
        if conversion or (field and not re.fullmatch(r'\d+|[A-Za-z_]\w*', field, re.ASCII)):
            raise ValueError('unsupported fmt field')
        if not field:
            field = str(automatic)
            automatic += 1
        elif field.isdigit():
            explicit = True
        fields.append((field, spec))
    if automatic and explicit:
        raise ValueError('mixed automatic and explicit fmt indices')
    return Counter(fields), automatic, text.count('{{'), text.count('}}')


def printf_tokens(text):
    tokens = []
    for match in PRINTF.finditer(text):
        if match[0] != '%%' and match[0].startswith('% '):
            # Prose such as "100% of" has no format argument.
            continue
        tokens.append(match.groups())
    return tokens


def validate_placeholders(source, target):
    if '\0' in target or any(ord(ch) < 32 and ch not in '\t\r\n' for ch in target):
        raise ValueError('invalid text control character')
    if '{' in source or '}' in source or '{' in target or '}' in target:
        try:
            expected = fmt_tokens(source)
        except ValueError:
            if re.findall(r'\{[^{}]*\}|[{}]', source) != re.findall(r'\{[^{}]*\}|[{}]', target):
                raise ValueError('literal brace content changed') from None
        else:
            if fmt_tokens(target) != expected:
                raise ValueError('fmt indices, specifications or escaped braces changed')
    if printf_tokens(target) != printf_tokens(source):
        raise ValueError('printf arguments or escaped percent signs changed')


def po_bytes(entries, version, locations):
    quote = lambda value: json.dumps(value, ensure_ascii=False)
    output = [f'msgid ""\nmsgstr {quote(HEADER.format(version=version))}']
    for source, target in sorted(entries.items()):
        places = locations.get(source, [])
        refs = '#: ' + ' '.join(places) + '\n' if places else ''
        output.append(f'{refs}msgid {quote(source)}\nmsgstr {quote(target)}')
    return ('\n\n'.join(output) + '\n').encode('utf-8')


def mo_bytes(entries, version):
    catalog = {'': HEADER.format(version=version), **{key: val for key, val in entries.items() if val}}
    keys = sorted(key.encode('utf-8') for key in catalog)
    values = [catalog[key.decode('utf-8')].encode('utf-8') for key in keys]
    count = len(keys)
    output = bytearray(struct.pack('<7I', 0x950412DE, 0, count, 28, 28 + count * 8, 0, 0))
    offset = 28 + count * 16
    for group in (keys, values):
        for value in group:
            output.extend(struct.pack('<2I', len(value), offset))
            offset += len(value) + 1
    output.extend(b'\0'.join(keys + values) + b'\0')
    result = bytes(output)
    probe = gettext.GNUTranslations(BytesIO(result))
    if any(probe.gettext(key) != value for key, value in catalog.items()):
        raise ValueError('MO round-trip failed')
    return result
