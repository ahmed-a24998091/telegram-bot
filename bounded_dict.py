"""قاموس محدود للكاش: حد أقصى لعدد العناصر وعمر افتراضي لكل عنصر.
التنضيف بيحصل عند الاستخدام نفسه، من غير خيط إضافي؛ الأقدم بيتشال الأول."""
import time
from collections.abc import MutableMapping


class TTLMap(MutableMapping):
    def __init__(self, ttl=3600, max_entries=256):
        self.ttl = ttl
        self.max_entries = max_entries
        self._data = {}

    def _expired(self, stamp, now):
        return now - stamp >= self.ttl

    def _prune(self):
        now = time.monotonic()
        stale = [k for k, pair in self._data.items() if self._expired(pair[1], now)]
        for key in stale:
            del self._data[key]
        while len(self._data) > self.max_entries:
            oldest = min(self._data, key=lambda k: self._data[k][1])
            del self._data[oldest]

    def __getitem__(self, key):
        value, stamp = self._data[key]
        if self._expired(stamp, time.monotonic()):
            del self._data[key]
            raise KeyError(key)
        return value

    def __setitem__(self, key, value):
        self._data[key] = (value, time.monotonic())
        self._prune()

    def __delitem__(self, key):
        del self._data[key]

    def __iter__(self):
        self._prune()
        return iter(self._data)

    def __len__(self):
        self._prune()
        return len(self._data)

    def touch(self, key):
        # مد عمر عنصر حي بدون تغيير قيمته.
        if key in self:
            self._data[key] = (self._data[key][0], time.monotonic())
