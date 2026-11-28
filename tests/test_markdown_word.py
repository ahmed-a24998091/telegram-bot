"""Deterministic Word export of the bot's own markdown-ish answers: tables, headings, bold, RTL."""
import ast
import io
import re
import types
import unittest
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


FIXTURE = (
    '| اسم الاداة | الاستخدام | ملاحظات |\n'
    '|------------|-----------|----------|\n'
    '| **LegalTech Egypt** | بحث قانوني وتلخيص قرارات المحاكم المصرية. | قاعدة بيانات محاكم مصر حتى 2023. |\n'
    '| **ContractAI** | تدقيق عقود تجارية وتحديد مخاطر. | بيشتغل على العربية والإنجليزية. |\n'
    '| **AI-Brief** | توليد مسودة مذكرات دفاعية. | محتاج مراجعة بشرية قبل التقديم. |\n'
    '\n'
    '### خلاصة سريعة\n'
    '- دور المحامي = **AI مساعدة، مش بديل**. يبقى دائمًا في التقييم القانوني، الأخلاقي، والاستراتيجية.\n'
    '- **أمان البيانات** أهم حاجة؛ أي خروقات ممكن تضر سمعة المكتب وتسبب مشاكل قانونية.\n'
    '- **التدريب المستمر** يخلّي المحامي يواكب التطورات ويستفيد بأفضل شكل.\n'
    '\n'
    'لو حابب تفاصيل أكتر عن أداة معينة أو نصايح لتطبيقها في مكتبك، قولّي!'
)


def load():
    path = Path(__file__).resolve().parents[1] / 'office_flow.py'
    nodes = [n for n in ast.parse(path.read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name in ('markdown_word', 'rtl', 'readable_links')]
    scope = {'re': re, 'io': io, 'OxmlElement': OxmlElement, 'qn': qn, 'Pt': Pt,
             'Inches': Inches, 'RGBColor': RGBColor, 'WD_ALIGN_PARAGRAPH': WD_ALIGN_PARAGRAPH}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), scope)
    return scope['markdown_word']


class MarkdownWordTests(unittest.TestCase):
    def setUp(self):
        self.convert = load()

    def test_fixture_builds_valid_docx(self):
        stream = self.convert(FIXTURE)
        self.assertEqual(stream.read(2), b'PK')
        stream.seek(0)
        doc = Document(stream)
        self.assertEqual(len(doc.tables), 1)
        table = doc.tables[0]
        self.assertEqual(len(table.columns), 3)
        self.assertEqual(len(table.rows), 4)  # header + 3 data rows, separator dropped
        self.assertEqual(table.rows[0].cells[0].text, 'اسم الاداة')
        # Header row bold, brand names bold inside cells.
        self.assertTrue(all(run.bold for run in table.rows[0].cells[0].paragraphs[0].runs if run.text))
        brand = table.rows[1].cells[0].paragraphs[0].runs
        self.assertTrue(any(run.bold and 'LegalTech Egypt' in run.text for run in brand))
        # Heading became a real Word heading, not literal ###.
        heads = [p for p in doc.paragraphs if p.style.name.startswith(('Heading', 'Title'))]
        self.assertTrue(any('خلاصة سريعة' in p.text for p in heads))
        self.assertFalse(any('###' in p.text for p in doc.paragraphs))
        # Bullets render without markdown dashes; bold kept without literal **.
        body = '\n'.join(p.text for p in doc.paragraphs)
        self.assertIn('• دور المحامي', body)
        self.assertNotIn('**', body)
        # RTL marking present on Arabic paragraphs.
        xml = doc.element.xml
        self.assertIn('w:rtl', xml)

    def test_wide_table_degrades_to_lines(self):
        wide = '| ' + ' | '.join('عمود' + str(i) for i in range(8)) + ' |\n| ' + ' | '.join(['قيمة'] * 8) + ' |'
        doc = Document(self.convert(wide))
        self.assertEqual(len(doc.tables), 0)
        self.assertTrue(any('عمود0' in p.text for p in doc.paragraphs))

    def test_long_lines_chunk_instead_of_refusing(self):
        doc = Document(self.convert('مقدمة قصيرة\n' + 'نص ' * 1200))
        self.assertTrue(sum(len(p.text) for p in doc.paragraphs) > 3000)

    def test_bounds_still_refuse_junk(self):
        for bad in ['', '   ', 'x' * 18001, '\n'.join(['سطر'] * 401)]:
            with self.assertRaises(ValueError):
                self.convert(bad)

    def test_plain_answer_without_markdown_still_builds(self):
        doc = Document(self.convert('إجابة عادية من غير أي تنسيق خاص.'))
        self.assertTrue(any('إجابة عادية' in p.text for p in doc.paragraphs))


if __name__ == '__main__':
    unittest.main()
