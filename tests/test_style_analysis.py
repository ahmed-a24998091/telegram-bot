"""Style analysis: deterministic numbers only, no verdicts, no AI detection."""
import os
import unittest

os.environ.setdefault('DATABASE_URL', 'postgres://stub-for-unit-tests')

# في اختبارات الوحدة مفيش قاعدة بيانات: بديل psycopg وهمي زي هارنس الاختبار.
import sys
import types


class _Cursor:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self):
        return self

    def execute(self, *a, **k):
        return self

    def fetchall(self):
        return []

    def fetchone(self):
        return None


_fake = types.ModuleType('psycopg')
_fake.connect = _Cursor
sys.modules['psycopg'] = _fake

import style_bot


SAMPLES = [
    'يا جماعة عايز أقولكم حاجة مهمة بقى، الموضوع مش صعب خالص. جربوا بنفسكم وقولولي',
    'كده تمام؟ انا شايف إن الفكرة حلوة أوي وناس كتير هتستفيد',
    'ماشي يا باشا، هبعتهولك دلوقتي على طول. متقلقش خالص!',
    'بصراحة ليه كده؟ مش فاهم حاجة من اللي بيحصل',
]


class StyleAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.stats = style_bot.analyze(SAMPLES)

    def test_counts(self):
        self.assertEqual(self.stats['samples'], 4)
        self.assertGreater(self.stats['words'], 0)
        self.assertAlmostEqual(self.stats['avg_words'],
                               round(self.stats['words'] / 4, 1))

    def test_punctuation_and_questions(self):
        self.assertEqual(self.stats['questions'], 2)
        self.assertEqual(self.stats['punct']['!'], 1)
        self.assertGreaterEqual(self.stats['punct']['.'], 2)

    def test_dialect_markers_counted(self):
        self.assertGreater(self.stats['dialect_hits'], 0)
        self.assertGreater(self.stats['dialect_ratio'], 0)

    def test_empty_and_short_inputs(self):
        self.assertIsNone(style_bot.analyze([]))
        self.assertIsNone(style_bot.analyze(['', '   ']))

    def test_report_is_numbers_only(self):
        text = style_bot.report(self.stats)
        self.assertIn('وصف حسابي', text)
        self.assertIn('مش تقييم', text)
        banned = ['ذكاء اصطناعي بنسبة', 'AI', 'انتحال', 'plagiarism', 'أصالة']
        for word in banned:
            self.assertNotIn(word, text)

    def test_report_contains_measurements(self):
        text = style_bot.report(self.stats)
        self.assertIn('متوسط الكلمات', text)
        self.assertIn('متوسط طول الجملة', text)
        self.assertIn('إيموجي', text)

    def test_style_hint_boundaries(self):
        hint = style_bot.style_hint(self.stats)
        self.assertIn('من غير ادعاء', hint)
        self.assertIn('قياسات', hint)
        self.assertEqual(style_bot.style_hint(None), '')

    def test_wants_own_style(self):
        self.assertTrue(style_bot.wants_own_style('اكتب بوست بأسلوبي'))
        self.assertTrue(style_bot.wants_own_style('عايز رد زي أسلوبي'))
        self.assertFalse(style_bot.wants_own_style('اكتب بوست عادي'))
        self.assertFalse(style_bot.wants_own_style(None))


if __name__ == '__main__':
    unittest.main()
