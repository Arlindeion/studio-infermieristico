"""Create a new release archive; refuse to overwrite a different frozen release."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sleep_terms import ARCHIVE_DIR, SLEEP_START_DECLARATION, SLEEP_START_OPTIONS, SLEEP_TERMS_SECTIONS, SLEEP_TERMS_UPDATED_LABEL, SLEEP_TERMS_VERSION


def freeze():
    payload = {'version': SLEEP_TERMS_VERSION, 'updated_label': SLEEP_TERMS_UPDATED_LABEL,
               'sections': SLEEP_TERMS_SECTIONS, 'start_options': SLEEP_START_OPTIONS,
               'start_declaration': SLEEP_START_DECLARATION}
    path = ARCHIVE_DIR / f'{SLEEP_TERMS_VERSION}.json'
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if json.loads(path.read_text()) != payload:
            raise ValueError('Non sovrascrivere una versione archiviata: incrementare SLEEP_TERMS_VERSION.')
    else:
        with path.open('x') as stream:
            stream.write(json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
    return path


if __name__ == '__main__':
    print(freeze())
