"""Deterministic Excel/Slides/PDF conversion of previous answers and direct-build routing."""
import ast
import io
import json
import re
import types
import unittest
from pathlib import Path

FIXTURE = (
    '| اسم الاداة | الاستخدام | ملاحظات |\n'
    '|------------|-----------|----------|\n'
    '| **LegalTech Egypt** | بحث قانوني وتلخيص قرارات. | قاعدة بيانات محاكم مصر حتى 2023. |\n'
    '| **ContractAI** | تدقيق عقود تجارية وتحديد مخاطر. | بيشتغل عربي وإنجليزي. |\n'
    '\n'
    '### خلاصة سريعة\n'
    '- دور المحامي = **AI مساعدة، مش بديل**.\n'
    '- **أمان البيانات** أهم حاجة.\n'
    '\n'
    '### الخطوات الجاية\n'
    '1. جرّب أداة واحدة.\n'
    '2. قيّم النتيجة مع زميل.\n'
)


def load(names, extra=None):
    path = Path(__file__).resolve().parents[1] / 'office_flow.py'
    nodes = [n for n in ast.parse(path.read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name in names]
    scope = {'re': re, 'json': json, 'io': io}
    if extra: scope.update(extra)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), scope)
    return scope


class MarkdownExcelTests(unittest.TestCase):
    def setUp(self):
        self.scope = load({'markdown_excel_data'})

    def test_table_becomes_sheet_and_prose_text_sheet(self):
        data = self.scope['markdown_excel_data'](FIXTURE)
        sheets = data['sheets']
        self.assertEqual(sheets[0]['headers'], ['اسم الاداة', 'الاستخدام', 'ملاحظات'])
        self.assertEqual(len(sheets[0]['rows']), 2)
        self.assertEqual(sheets[0]['rows'][0][0], 'LegalTech Egypt')  # bold markers stripped
        text_sheet = [s for s in sheets if s['name'] == 'النص']
        self.assertTrue(text_sheet)
        self.assertTrue(any('أمان البيانات' in r[0] for r in text_sheet[0]['rows']))

    def test_wide_table_joined_not_dropped(self):
        wide = '| ' + ' | '.join('ع'+str(i) for i in range(14)) + ' |\n| ' + ' | '.join(['v']*14) + ' |'
        data = self.scope['markdown_excel_data'](wide)
        self.assertEqual(len(data['sheets'][0]['headers']), 12)
        self.assertIn('ع12', data['sheets'][0]['headers'][11])

    def test_overflow_tables_fold_into_extra_sheet(self):
        text = '\n\n'.join('| h%d |\n|---|\n| x |' % i for i in range(10))
        data = self.scope['markdown_excel_data'](text)
        self.assertEqual(len(data['sheets']), 8)
        self.assertEqual(data['sheets'][-1]['name'], 'جداول إضافية')

    def test_bounds(self):
        for bad in ['', 'x' * 18001, '\n'.join(['س'] * 401)]:
            with self.assertRaises(ValueError):
                self.scope['markdown_excel_data'](bad)


class MarkdownSlidesTests(unittest.TestCase):
    def setUp(self):
        self.scope = load({'markdown_slides_data'})

    def test_headings_bullets_and_table_rows(self):
        data = self.scope['markdown_slides_data'](FIXTURE)
        slides = data['slides']
        self.assertTrue(1 <= len(slides) <= 8)
        for s in slides:
            self.assertTrue(1 <= len(s['bullets']) <= 4)
            self.assertTrue(all(len(b) <= 115 for b in s['bullets']))
            self.assertTrue(len(s['title']) <= 65)
        titles = [s['title'] for s in slides]
        self.assertIn('خلاصة سريعة', titles)
        self.assertIn('الخطوات الجاية', titles)

    def test_long_bullets_chunked(self):
        data = self.scope['markdown_slides_data']('### قسم\n- ' + 'نقطة طويلة ' * 60)
        self.assertTrue(all(len(b) <= 115 for s in data['slides'] for b in s['bullets']))
        self.assertTrue(any(s['title'].endswith('(تابع)') for s in data['slides']))

    def test_more_than_eight_slides_refused(self):
        text = '\n'.join('### قسم %d\n- نقطة' % i for i in range(12))
        with self.assertRaises(ValueError):
            self.scope['markdown_slides_data'](text)


class KindOfPdfTests(unittest.TestCase):
    def setUp(self):
        self.kind_of = load({'kind_of'})['kind_of']

    def test_pdf_phrases(self):
        for text in ['اعملها PDF', 'حطها في ملف بي دي اف', '/pdf', 'عايزها بيدف']:
            with self.subTest(text=text):
                self.assertEqual(self.kind_of(text), 'pdf')

    def test_other_kinds_unchanged(self):
        self.assertEqual(self.kind_of('اعملها في وورد'), 'word')
        self.assertEqual(self.kind_of('اعملها إكسل'), 'excel')
        self.assertEqual(self.kind_of('اعملها بوربوينت'), 'slides')
        self.assertIsNone(self.kind_of('إيه أخبارك'))


class BuildRoutingTests(unittest.TestCase):
    def run_build(self, direct, kind, source='محتوى سابق'):
        calls = []
        __import__('os').environ['CONVERTER_URL'] = 'https://converter.test'
        bot = types.SimpleNamespace(
            send=lambda *a: None, GROQ_MODEL='stub-model',
            tg=lambda m, **k: {'ok': True})
        sem = types.SimpleNamespace(acquire=lambda blocking=False: True, release=lambda: None)
        import requests as real_requests
        real_requests.post = lambda *a, **k: calls.append('groq' if 'groq' in a[0] else 'convert') or types.SimpleNamespace(
            content=b'%PDF-1.4 x', raise_for_status=lambda: None,
            json=lambda: {'choices': [{'message': {'content': json.dumps({'title': 't', 'sections': [{'heading': 'h', 'paragraphs': ['p']}]}, ensure_ascii=False)}}]})
        scope = load({'build'}, {
            'bot': bot, 'LOCK': sem,
            'markdown_word': lambda s: io.BytesIO(b'docx-bytes'),
            'markdown_excel_data': lambda s: {'sheets': [{'name': 'ن', 'headers': ['ح'], 'rows': [['ق']]}]},
            'markdown_slides_data': lambda s: {'slides': [{'title': 'ش', 'bullets': ['ن'], 'notes': ''}]},
            'word': lambda d: io.BytesIO(b'docx-bytes'),
            'excel': lambda d: io.BytesIO(b'xlsx-bytes'),
            'slides': lambda d: io.BytesIO(b'pptx-bytes'),
            'G': types.SimpleNamespace(parse_data=lambda raw, kind: json.loads(raw)),
        })
        scope['build'](1, kind, source, 'طلب', direct=direct)
        return calls

    def test_direct_never_calls_groq(self):
        for kind in ('word', 'excel', 'slides', 'pdf'):
            with self.subTest(kind=kind):
                self.assertNotIn('groq', self.run_build(True, kind))

    def test_pdf_converts_docx_stream(self):
        self.assertIn('convert', self.run_build(True, 'pdf'))
        self.assertIn('convert', self.run_build(False, 'pdf'))

    def test_new_content_uses_model(self):
        self.assertIn('groq', self.run_build(False, 'word'))


if __name__ == '__main__':
    unittest.main()
