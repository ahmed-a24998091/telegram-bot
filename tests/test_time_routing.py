"""Time questions route to the local world-clock answer, never the slow model chain."""
import ast
from pathlib import Path
import re
import types
import unittest


def helper():
    path = Path(__file__).resolve().parents[1] / 'voice_bot.py'
    nodes = [n for n in ast.parse(path.read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name == 'geo_request']
    scope = {'re': re}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), scope)
    return scope


class TimeRoutingTests(unittest.TestCase):
    def setUp(self):
        self.scope = helper()
        self.sent = []
        self.calls = []
        self.scope['bot'] = types.SimpleNamespace(send=lambda chat, text: self.sent.append(text))
        for name in ('global_weather', 'global_prayers', 'global_time'):
            self.scope[name] = (lambda n: lambda place, *a: self.calls.append((n, place)) or 'ANSWER')(name)

    def route(self, text):
        return self.scope['geo_request']({'chat': {'id': 1, 'type': 'private'}, 'text': text})

    def test_time_command(self):
        self.assertTrue(self.route('/time Kampala, Uganda'))
        self.assertEqual(self.calls, [('global_time', 'Kampala, Uganda')])

    def test_natural_time_question(self):
        self.assertTrue(self.route('الساعة كام في أوغندا'))
        self.assertEqual(self.calls, [('global_time', 'أوغندا')])

    def test_natural_time_word(self):
        self.assertTrue(self.route('الوقت في لندن'))
        self.assertEqual(self.calls, [('global_time', 'لندن')])

    def test_bare_clock_question_defaults_to_cairo(self):
        self.assertTrue(self.route('الساعة كام؟'))
        self.assertEqual(self.calls, [('global_time', '')])

    def test_non_place_time_phrase_falls_through_to_model(self):
        self.assertFalse(self.route('الوقت المناسب للدراسة'))
        self.assertEqual(self.calls, [])

    def test_weather_and_prayer_still_route(self):
        self.assertTrue(self.route('الجو في لندن'))
        self.assertTrue(self.route('/prayer الرياض'))
        self.assertEqual([c[0] for c in self.calls], ['global_weather', 'global_prayers'])

    def test_subscription_wording_never_intercepted(self):
        self.assertFalse(self.route('/time لندن ذكرني كل يوم'))
        self.assertEqual(self.calls, [])


if __name__ == '__main__':
    unittest.main()
