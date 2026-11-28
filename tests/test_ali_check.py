import ast, re, threading, types, unittest, urllib.parse
from pathlib import Path

class AliCheckPure(unittest.TestCase):
    def scope(self):
        p = Path(__file__).resolve().parents[1] / 'ali_bot.py'
        names = ['normalize_digits', 'extract_product_id', 'is_ali_short_link', 'parse_numbers', 'verdict',
                 'verdict_text', 'similar_search_url', 'similar_reply', 'parse_meta']
        nodes = [n for n in ast.parse(p.read_text()).body
                 if isinstance(n, (ast.FunctionDef, ast.Assign)) and
                 (isinstance(n, ast.Assign) or n.name in names)]
        keep = []
        for n in nodes:
            if isinstance(n, ast.Assign):
                tgt = n.targets[0]
                if isinstance(tgt, ast.Name) and tgt.id in ('AR_DIGITS', 'COLOR_WORD', 'DISCLAIMER', 'RUBRIC', 'INTRO'):
                    keep.append(n)
            else:
                keep.append(n)
        scope = {'re': re, 'urllib': urllib, 'time': __import__('time'), 'threading': threading}
        exec(compile(ast.Module(body=keep, type_ignores=[]), str(p), 'exec'), scope)
        return scope

    def test_extract_product_id(self):
        s = self.scope()
        self.assertEqual(s['extract_product_id']('شوف ده https://www.aliexpress.com/item/1005007438002437.html?spm=a2g0o'), '1005007438002437')
        self.assertEqual(s['extract_product_id']('https://www.aliexpress.us/item/3256807251687685.html'), '3256807251687685')
        self.assertEqual(s['extract_product_id']('aliexpress.ru/item/123456789.html'), '123456789')
        self.assertIsNone(s['extract_product_id']('https://a.aliexpress.com/_m0xyz'))
        self.assertIsNone(s['extract_product_id']('كلام من غير لينك'))
        self.assertTrue(s['is_ali_short_link']('https://a.aliexpress.com/_m0xyz'))
        self.assertFalse(s['is_ali_short_link']('https://www.aliexpress.com/item/1005007438002437.html'))

    def test_arabic_digits(self):
        s = self.scope()
        f = s['parse_numbers']('التقييم ٤٫٧ من ٥، المراجعات ٢٣٠، البائع ٩٦٪')
        self.assertAlmostEqual(f['rating'], 4.7)
        self.assertEqual(f['reviews'], 230)
        self.assertAlmostEqual(f['seller'], 96.0)

    def test_pasted_numbers_english(self):
        s = self.scope()
        f = s['parse_numbers']('rating 4.6/5, 1,250 reviews, 3000 orders, seller 97.4% positive')
        self.assertAlmostEqual(f['rating'], 4.6)
        self.assertEqual(f['reviews'], 1250)
        self.assertEqual(f['orders'], 3000)
        self.assertAlmostEqual(f['seller'], 97.4)

    def test_ocr_style_text(self):
        s = self.scope()
        f = s['parse_numbers']('4.8 523 Reviews 2,000+ sold 95.5% Positive feedback')
        self.assertAlmostEqual(f.get('rating', 0), 4.8)
        self.assertEqual(f['reviews'], 523)
        self.assertEqual(f['orders'], 2000)
        self.assertAlmostEqual(f['seller'], 95.5)

    def test_verdict_boundaries(self):
        s = self.scope()
        v = s['verdict']
        self.assertEqual(v({'rating': 4.6, 'reviews': 150, 'seller': 96.0})[0], 'green')
        self.assertEqual(v({'rating': 4.1, 'reviews': 500, 'seller': 98.0})[0], 'red')
        self.assertEqual(v({'rating': 4.8, 'reviews': 5})[0], 'red')
        self.assertEqual(v({'rating': 4.6, 'reviews': 200, 'seller': 88.0})[0], 'red')
        self.assertEqual(v({'rating': 4.4, 'reviews': 150})[0], 'yellow')
        self.assertEqual(v({'rating': 4.7, 'reviews': 40})[0], 'yellow')
        color, notes = v({'rating': 4.6, 'reviews': 150})
        self.assertEqual(color, 'green')
        self.assertTrue(any('البائع' in n for n in notes))
        color, missing = v({'rating': 4.6})
        self.assertIsNone(color)
        self.assertTrue(any('المراجعات' in m for m in missing))
        color, missing = v({})
        self.assertIsNone(color)
        color, missing = v({'reviews': 300})
        self.assertIsNone(color)

    def test_verdict_text_never_guesses(self):
        s = self.scope()
        t = s['verdict_text']({'rating': 4.6}, 'من أرقامك')
        self.assertIn('مش هخمن', t)
        self.assertNotIn('🟢', t)
        t = s['verdict_text']({'rating': 4.7, 'reviews': 300, 'seller': 97.0}, 'من سكرين شوت')
        self.assertIn('🟢', t)
        self.assertIn('مش تقييم Alitools', t)
        self.assertIn('المعايير', t)

    def test_parse_meta_public_shell(self):
        s = self.scope()
        html = ('<meta property="og:url" content="//www.aliexpress.com/item/3256813008730911.html" />'
                '<meta property="og:title" content="French Hand And Foot Wear Nail Set Summer Short Square Matte - AliExpress 66" />'
                '<meta property="og:image" content="https://ae-pic-a1.aliexpress-media.com/kf/x.jpg"/>')
        meta = s['parse_meta'](html)
        self.assertEqual(meta['title'], 'French Hand And Foot Wear Nail Set Summer Short Square Matte')
        self.assertTrue(meta['image'].startswith('https://'))
        self.assertIsNone(s['parse_meta']('<html><head></head></html>'))
        self.assertIsNone(s['parse_meta']('<meta property="og:title" content=""/>'))

    def test_similar_url(self):
        s = self.scope()
        u = s['similar_search_url']('سماعة بلوتوث ٢٠٢٦')
        self.assertTrue(u.startswith('https://www.aliexpress.com/wholesale?SearchText='))
        self.assertIn('%D8%B3', u)
        r = s['similar_reply']('earbuds')
        self.assertIn('مقدرش أتحقق', r)
        self.assertIn('aliexpress.com/wholesale', r)

if __name__ == '__main__':
    unittest.main()
