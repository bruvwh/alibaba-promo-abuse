"""Rebuild the README chart from saved notebook output; no queries or model fitting."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / 'notebooks' / '06_final_test_evaluation.ipynb'
OUTPUT = ROOT / 'docs' / 'assets' / 'review_capacity.png'


def read_saved_capacity_rows():
    """Find the printed capacity table by its column names, not a cell index."""
    notebook = json.loads(NOTEBOOK.read_text())
    candidates = []
    for cell in notebook['cells']:
        for output in cell.get('outputs', []):
            raw = output.get('data', {}).get('text/plain', '')
            text = ''.join(raw) if isinstance(raw, list) else raw
            if all(name in text for name in ['true_positives', 'false_positives', 'precision_at_k']):
                rows = re.findall(r'^\s*(100|250|500)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$', text, re.M)
                if len(rows) == 3:
                    candidates.append([tuple(map(int, row)) for row in rows])
    if len(candidates) != 1:
        raise ValueError('Expected one saved capacity table with three rows in notebook 06.')
    rows = candidates[0]
    for capacity, reviewed, positives, true, false in rows:
        if reviewed != 3 * capacity or true + false != reviewed or not 0 <= true <= positives:
            raise ValueError('Saved capacity counts are inconsistent with the three-week test.')
    return rows


def main():
    # Keep font caches out of the project and avoid requiring a writable home directory.
    with tempfile.TemporaryDirectory(prefix='promo-figure-') as cache:
        os.environ.setdefault('MPLCONFIGDIR', cache)
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        from matplotlib.ticker import PercentFormatter

        rows = read_saved_capacity_rows()
        plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 12})
        fig, ax = plt.subplots(figsize=(10, 4.6), facecolor='white')
        fig.subplots_adjust(left=.08, right=.98, top=.73, bottom=.23)
        x = list(range(len(rows)))
        precision = [r[3] / r[1] * 100 for r in rows]
        recall = [r[3] / r[2] * 100 for r in rows]
        for offset, values, color, label in [(-.18, precision, '#176B87', 'Precision: positives among reviewed'),
                                             (.18, recall, '#A44420', 'Recall: share of all positives found')]:
            bars = ax.bar([v + offset for v in x], values, width=.32, color=color, label=label)
            ax.bar_label(bars, labels=[f'{v:.1f}%' for v in values], padding=5, fontsize=12, color='#1F2937')
        ax.set_xticks(x, [f'{r[0]} reviews / week' for r in rows])
        ax.set_ylim(0, 100)
        ax.yaxis.set_major_formatter(PercentFormatter())
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.set_axisbelow(True)
        ax.grid(axis='y', color='#E5E7EB', linewidth=.7)
        for spine in ax.spines.values(): spine.set_visible(False)
        ax.tick_params(axis='both', length=0, pad=8, labelcolor='#374151')
        fig.text(.08, .94, 'More reviews improve coverage, with lower precision', fontsize=17, weight='bold', color='#111827')
        fig.text(.08, .87, 'Held-out test · 3 weeks · 1,549 positive user-weeks · controlled abuse labels', fontsize=11, color='#4B5563')
        fig.legend(*ax.get_legend_handles_labels(), loc='lower left', bbox_to_anchor=(.07, .025), frameon=False, ncol=2, fontsize=10)
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(OUTPUT, dpi=180, facecolor='white', metadata={'Software': 'Matplotlib'})
        plt.close(fig)
    print(f'Wrote {OUTPUT.relative_to(ROOT)} from saved notebook 06 counts.')


if __name__ == '__main__':
    main()
