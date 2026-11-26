import json, hashlib, re
from pathlib import Path
from collections import Counter

BASE = Path(__file__).parent
MANIFEST = json.loads((BASE / 'manifest.json').read_text(encoding='utf-8'))

APPROVED_CATS = {
    'AGE','BUILDINGNUM','CITY','CREDITCARDNUMBER','DATE','DRIVERLICENSENUM',
    'EMAIL','GENDER','GIVENNAME','IDCARDNUM','PASSPORTNUM','SEX','SOCIALNUM',
    'STREET','SURNAME','TAXNUM','TELEPHONENUM','TITLE','ZIPCODE',
    'COMPANY','SALARY','AMOUNT'
}

V1_PATTERN = re.compile(r'\[([A-Z][A-Z0-9]*)_(\d+)\]')
LEGACY_PATTERN = re.compile(r'\b(PERSON|COMPANY|SALARY)_\d{3}\b')

FILES = [
    'employment_contracts_fr.json',
    'employment_contracts_en.json',
    'invoices_fr.json',
    'invoices_en.json',
    'cvs_fr.json',
    'cvs_en.json',
]

# --- SHA-256 ---
print('=== SHA-256 VERIFICATION ===')
sha_ok = True
for fname in FILES:
    actual = hashlib.sha256((BASE / fname).read_bytes()).hexdigest()
    expected = MANIFEST['files'][fname]['sha256']
    status = 'OK' if actual == expected else 'MISMATCH'
    if actual != expected:
        sha_ok = False
    print(f'  {fname}: {status}')
    if actual != expected:
        print(f'    expected: {expected}')
        print(f'    actual  : {actual}')

# --- Load all ---
all_docs = []
for fname in FILES:
    docs = json.loads((BASE / fname).read_text(encoding='utf-8'))
    all_docs.extend(docs)

print(f'\n=== TOTAL DOCUMENTS: {len(all_docs)} (expected 60) ===')

# --- Distribution ---
type_lang = Counter((d['document_type'], d['language']) for d in all_docs)
diff_counts = Counter(d['difficulty'] for d in all_docs)
print('Distribution by (type, language):')
for k, v in sorted(type_lang.items()):
    expected_count = 10
    status = 'OK' if v == expected_count else f'WRONG (expected {expected_count})'
    print(f'  {k}: {v} {status}')
print('Difficulty:')
expected_diff = {'easy': 24, 'medium': 24, 'difficult': 12}
for k, v in sorted(diff_counts.items()):
    exp = expected_diff.get(k, '?')
    status = 'OK' if v == exp else f'WRONG (expected {exp})'
    print(f'  {k}: {v} {status}')

# --- Unique IDs ---
all_ids = [d['sample_id'] for d in all_docs]
uniq_ids = set(all_ids)
print(f'\nUnique sample_ids: {len(uniq_ids)} / {len(all_docs)}')
if len(uniq_ids) != len(all_docs):
    dups = [k for k, v in Counter(all_ids).items() if v > 1]
    print(f'  DUPLICATES: {dups}')

# --- Required fields ---
print('\n=== FIELD PRESENCE ===')
required = {'sample_id', 'document_type', 'language', 'difficulty', 'anonymized_text', 'dataset_version'}
missing_fields = {}
for d in all_docs:
    missing = required - set(d.keys())
    if missing:
        missing_fields[d.get('sample_id', '?')] = missing
if missing_fields:
    for sid, mf in missing_fields.items():
        print(f'  MISSING in {sid}: {mf}')
else:
    print('  All required fields present in all 60 docs.')

# --- V1 categories ---
print('\n=== V1 PLACEHOLDER VERIFICATION ===')
unknown_cats = {}
legacy_found = {}
cats_used = set()
for d in all_docs:
    text = d['anonymized_text']
    leg = LEGACY_PATTERN.findall(text)
    if leg:
        legacy_found[d['sample_id']] = leg
    matches = V1_PATTERN.findall(text)
    for cat, idx in matches:
        cats_used.add(cat)
    bad = [cat for cat, idx in matches if cat not in APPROVED_CATS]
    if bad:
        unknown_cats[d['sample_id']] = bad

if legacy_found:
    print(f'  LEGACY placeholders: {legacy_found}')
else:
    print('  No legacy placeholders found.')
if unknown_cats:
    print(f'  Unknown categories: {unknown_cats}')
else:
    print('  All placeholders use approved categories.')
print(f'  Categories used across dataset: {sorted(cats_used)}')

# --- dataset_version ---
wrong_ver = [d['sample_id'] for d in all_docs if d.get('dataset_version') != '1.0']
all_ver_ok = 'YES' if not wrong_ver else str(wrong_ver)
print(f'  dataset_version=1.0 on all docs: {all_ver_ok}')

# --- V1 request simulation ---
print('\n=== V1 REQUEST FORMAT SIMULATION ===')
FORBIDDEN = {'difficulty', 'dataset_version', 'ground_truth', 'expected'}
v1_requests = []
for d in all_docs:
    req = {
        'schema_version': '1.0',
        'document_id': d['sample_id'],
        'document_type': d['document_type'],
        'language': d['language'],
        'anonymized_text': d['anonymized_text'],
    }
    v1_requests.append(req)
print(f'  V1 requests built: {len(v1_requests)}')
any_leak = any({k for k in r if k in FORBIDDEN} for r in v1_requests)
print(f'  No forbidden fields leaked: {"YES" if not any_leak else "NO - LEAK DETECTED"}')
wrong_len = [r['document_id'] for r in v1_requests if len(r) != 5]
print(f'  All requests have exactly 5 fields: {"YES" if not wrong_len else wrong_len}')

# --- Duplicate check vs existing datasets ---
print('\n=== DUPLICATE CHECK vs EXISTING DATASETS ===')
existing_datasets = [
    Path('datasets/synthetic/employment_contracts.json'),
    Path('datasets/synthetic/smoke_bilingual.json'),
    Path('datasets/synthetic/hybrid_integration_fixtures.json'),
]
existing_ids = set()
existing_texts = set()
for ep in existing_datasets:
    if ep.exists():
        raw = json.loads(ep.read_text(encoding='utf-8'))
        # Handle different formats
        if isinstance(raw, list):
            for d in raw:
                if 'sample_id' in d:
                    existing_ids.add(d['sample_id'])
                if 'anonymized_text' in d:
                    existing_texts.add(d['anonymized_text'].strip()[:100])
        elif isinstance(raw, dict):
            # fixture format: {key: {request: ..., expected: ...}} or {key: {anonymized_text: ...}}
            for k, v in raw.items():
                if isinstance(v, dict):
                    req = v.get('request', v)
                    if 'document_id' in req:
                        existing_ids.add(req['document_id'])
                    if 'anonymized_text' in req:
                        existing_texts.add(req['anonymized_text'].strip()[:100])

eval_ids = set(d['sample_id'] for d in all_docs)
id_overlap = eval_ids & existing_ids
print(f'  ID overlap with existing datasets: {id_overlap if id_overlap else "NONE"}')

text_overlap = []
for d in all_docs:
    snippet = d['anonymized_text'].strip()[:100]
    if snippet in existing_texts:
        text_overlap.append(d['sample_id'])
print(f'  Text overlap (first 100 chars): {text_overlap if text_overlap else "NONE"}')

print('\n=== VALIDATION COMPLETE ===')
