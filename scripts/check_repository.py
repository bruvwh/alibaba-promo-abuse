"""Check local documentation links and Python/notebook structure without execution.

Uses only the standard library. Does not import project/cloud dependencies, run
notebook cells, validate credentials, or contact external services.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def check_links(text: str, path: Path) -> list[str]:
    """Check inline Markdown file links; external URLs and anchors are excluded."""
    errors = []
    text = re.sub(r'^```.*?^```\s*$', '', text, flags=re.M | re.S)
    for raw in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)', text):
        target = raw.strip().split(' "', 1)[0].strip('<>')
        parts = urlsplit(target)
        if parts.scheme or parts.netloc or not parts.path:
            continue
        relative = unquote(parts.path)
        destination = ROOT / relative.lstrip('/') if relative.startswith('/') else path.parent / relative
        if not destination.exists():
            errors.append(f'{path.relative_to(ROOT)}: missing link target {target}')
    return errors


def check_notebook(path: Path) -> tuple[list[str], int]:
    errors = []
    label = str(path.relative_to(ROOT))
    try:
        notebook = json.loads(path.read_text())
        if notebook.get('nbformat') != 4 or not isinstance(notebook.get('cells'), list):
            return [f'{label}: expected a version 4 notebook with cells'], 0
        code_cells = 0
        for index, cell in enumerate(notebook['cells'], 1):
            source = cell.get('source', '')
            source = ''.join(source) if isinstance(source, list) else source
            if cell.get('cell_type') == 'markdown':
                errors.extend(check_links(source, path))
            elif cell.get('cell_type') == 'code':
                code_cells += 1
                # Current notebooks use plain Python. If magics are introduced,
                # update this check to parse them explicitly rather than execute them.
                try:
                    ast.parse(source, filename=f'{label}:cell {index}')
                except SyntaxError as error:
                    errors.append(f'{label}: cell {index}: {error.msg}')
                if any(output.get('output_type') == 'error' for output in cell.get('outputs', [])):
                    errors.append(f'{label}: cell {index} contains a saved error output')
        return errors, code_cells
    except (ValueError, KeyError, TypeError) as error:
        return [f'{label}: invalid notebook structure: {error}'], 0


def main() -> int:
    errors = []
    markdown = [ROOT / 'README.md']
    for directory in ['docs', 'notebooks', 'dbt_promo_abuse']:
        # Only public documentation; skip generated dbt packages and targets.
        markdown.extend(p for p in (ROOT / directory).rglob('*.md')
                        if not {'target', 'dbt_packages', 'logs'}.intersection(p.parts))
    for path in markdown:
        errors.extend(check_links(path.read_text(), path))

    notebooks = sorted((ROOT / 'notebooks').glob('*.ipynb'))
    code_cells = 0
    for path in notebooks:
        found, count = check_notebook(path)
        errors.extend(found)
        code_cells += count

    python_files = [p for directory in ['src', 'scripts', 'tests']
                    for p in (ROOT / directory).rglob('*.py')]
    for path in python_files:
        try:
            ast.parse(path.read_text(), filename=str(path.relative_to(ROOT)))
        except SyntaxError as error:
            errors.append(f'{path.relative_to(ROOT)}: {error.msg}')

    model_files = list((ROOT / 'dbt_promo_abuse' / 'models').rglob('*.sql'))
    model_names = {path.stem for path in model_files}
    sql_files = model_files + list((ROOT / 'dbt_promo_abuse' / 'tests').glob('*.sql'))
    for path in sql_files:
        for name in re.findall(r"ref\(['\"]([^'\"]+)['\"]\)", path.read_text()):
            if name not in model_names:
                errors.append(f'{path.relative_to(ROOT)}: missing dbt model {name}')

    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'PASS: local links in {len(markdown)} Markdown files and {len(notebooks)} notebooks; '
          f'{code_cells} notebook code cells and {len(python_files)} Python files parse; '
          f'no saved notebook errors; dbt references resolve across {len(model_files)} models.')
    print('No notebooks, SQL, cloud calls, or external links were executed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
