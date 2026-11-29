"""Clock place extraction strips trailing filler phrases before geocoding."""
import ast
from pathlib import Path
import re
import unicodedata
import unittest


def helpers():
    path = Path(__file__).resolve().parents[1] / 'intent_bundle.py'
    names = {'clock_normalize', 'clock_request'}
    nodes = [n for n in ast.parse(path.read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name in names]
    scope = {'re': re, 'unicodedata': unicodedata, 'CLOCK_CONTEXT': {}}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), scope)
    return scope


class ClockPlaceCleanupTests(unittest.TestCase):
    def setUp(self):
        self.scope = helpers()

    def route(self, text):
        return self.scope['clock_request'](text, 1, '', 1000.0)

    def test_filler_phrases_removed(self):
        for text in ('الساعة كام دلوقتي بتوقيت غزه على سيبل المثال',
                     'الساعة كام دلوقتي بتوقيت غزة على سبيل المثال',
                     'الساعة كام في غزة دلوقتي مثلاً',
                     'الوقت في طوكيو مثلا',
                     'الساعة كام بتوقيت غزة تقريباً'):
            self.assertEqual(self.route(text), self.route(text).split()[0],
                             msg=text)
            self.assertNotIn('المثال', self.route(text))
            self.assertNotIn('مثلا', self.route(text))

    def test_gaza_places_resolve_clean(self):
        self.assertEqual(self.route('الساعة كام دلوقتي بتوقيت غزه على سيبل المثال'), 'غزه')
        self.assertEqual(self.route('الساعة كام في غزة'), 'غزة')
        self.assertEqual(self.route('الوقت في طوكيو مثلا'), 'طوكيو')

    def test_real_places_untouched(self):
        self.assertEqual(self.route('الساعة كام في نيويورك'), 'نيويورك')
        self.assertEqual(self.route('الساعة كام في المملكة المتحدة'), 'المملكة المتحدة')


if __name__ == '__main__':
    unittest.main()
