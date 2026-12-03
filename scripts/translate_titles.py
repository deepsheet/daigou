# -*- coding: utf-8 -*-

"""
批量翻译商品标题（P1-10）

扫描 dg_products，把 title_en 翻成 es/fr/de 并写回 payload.title_i18n。
失败的条目保持原样（页面回退英文）。

用法：
    python scripts/translate_titles.py --dry-run
    python scripts/translate_titles.py --limit 50
    python scripts/translate_titles.py --langs es,fr
"""

import argparse
import json
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.common import db  # noqa: E402
from src.services import translate  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description='批量翻译商品标题')
    parser.add_argument('--limit', type=int, default=200)
    parser.add_argument('--langs', default='es,fr,de')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)

    langs = tuple(x.strip() for x in args.langs.split(',') if x.strip())
    rows = db.query_all('SELECT id, payload FROM dg_products ORDER BY updated_at DESC LIMIT %s',
                        (args.limit,))
    done = skipped = failed = 0
    for row in rows:
        try:
            snapshot = json.loads(row['payload'] or '{}')
        except (TypeError, ValueError):
            continue
        text = snapshot.get('title_en') or snapshot.get('title_zh') or ''
        if not text:
            continue
        existing = snapshot.get('title_i18n') or {}
        missing = [lang for lang in langs if not existing.get(lang)]
        if not missing:
            skipped += 1
            continue
        translated = dict(existing)
        for lang in missing:
            value = translate.translate_text(text, lang)
            if value:
                translated[lang] = value
        if not translated:
            failed += 1
            continue
        snapshot['title_i18n'] = translated
        print('[ok] %s -> %s' % (text[:40], ', '.join('/'.join(translated.get(l, '')[:20] for l in [lang]) for lang in missing)))
        if not args.dry_run:
            db.execute('UPDATE dg_products SET payload=%s, updated_at=NOW() WHERE id=%s',
                       (json.dumps(snapshot, ensure_ascii=False), row['id']))
        done += 1

    print('done: translated=%d skipped=%d failed=%d%s' % (done, skipped, failed,
                                                          ' (dry-run)' if args.dry_run else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
