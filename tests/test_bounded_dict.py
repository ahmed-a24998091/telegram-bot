"""TTLMap bounds: entries expire, oldest evicted past max, dict API intact."""
import unittest
from unittest.mock import patch

from bounded_dict import TTLMap


class TTLMapTests(unittest.TestCase):
    def test_set_get_contains(self):
        m = TTLMap(60, 10)
        m['a'] = 1
        self.assertEqual(m['a'], 1)
        self.assertIn('a', m)
        self.assertEqual(len(m), 1)

    def test_get_default_and_pop(self):
        m = TTLMap(60, 10)
        self.assertEqual(m.get('missing', -1), -1)
        m['b'] = 'x'
        self.assertEqual(m.pop('b', None), 'x')
        self.assertNotIn('b', m)
        self.assertIsNone(m.pop('b', None))

    def test_setdefault_keeps_list_mutable(self):
        m = TTLMap(60, 10)
        m.setdefault('c', []).append('one')
        m.setdefault('c', []).append('two')
        self.assertEqual(m['c'], ['one', 'two'])

    def test_expiry(self):
        m = TTLMap(100, 10)
        with patch('bounded_dict.time.monotonic', return_value=1000.0):
            m['old'] = 'v'
        with patch('bounded_dict.time.monotonic', return_value=1101.0):
            self.assertNotIn('old', m)
            self.assertEqual(m.get('old', 'gone'), 'gone')
            self.assertRaises(KeyError, m.__getitem__, 'old')

    def test_max_entries_evicts_oldest(self):
        m = TTLMap(9999, 3)
        with patch('bounded_dict.time.monotonic', return_value=100.0):
            m['one'] = 1
        with patch('bounded_dict.time.monotonic', return_value=101.0):
            m['two'] = 2
            m['three'] = 3
            m['four'] = 4
        self.assertEqual(len(m), 3)
        self.assertNotIn('one', m)
        self.assertIn('four', m)

    def test_items_iteration_unwrapped(self):
        m = TTLMap(60, 10)
        m['k'] = ('stamp', 'payload')
        items = list(m.items())
        self.assertEqual(items, [('k', ('stamp', 'payload'))])

    def test_clear(self):
        m = TTLMap(60, 10)
        m['a'] = 1
        m.clear()
        self.assertEqual(len(m), 0)


if __name__ == '__main__':
    unittest.main()
