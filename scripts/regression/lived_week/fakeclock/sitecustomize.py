"""Fake clock for the lived-week stress test (scratch only, not part of Chronos).

Set CHRONOS_FAKE_CLOCK to a file holding "<fake ISO time> <real epoch>".
datetime.now()/today()/date.today() then return the fake time plus the real
time elapsed since <real epoch>, so the clock keeps ticking. Rewrite the file
to jump. time.time() is untouched (Chronos uses it only for elapsed times).
Same trick as freezegun: subclasses whose metaclass keeps isinstance() true
for real date/datetime objects (e.g. dates parsed by YAML).
"""
import datetime as _dt
import os as _os

_FILE = _os.environ.get("CHRONOS_FAKE_CLOCK")
if _FILE:
    _RealDate = _dt.date
    _RealDatetime = _dt.datetime
    _cache = {"mtime": None, "offset": _dt.timedelta(0)}

    def _offset():
        try:
            mtime = _os.path.getmtime(_FILE)
            if mtime != _cache["mtime"]:
                with open(_FILE, encoding="utf-8") as fh:
                    fake_iso, anchor = fh.read().split()[:2]
                fake = _RealDatetime.fromisoformat(fake_iso)
                _cache["offset"] = fake - _RealDatetime.fromtimestamp(float(anchor))
                _cache["mtime"] = mtime
        except Exception:
            pass
        return _cache["offset"]

    class _DateMeta(type):
        def __instancecheck__(cls, obj):
            return isinstance(obj, _RealDate)

        def __subclasscheck__(cls, sub):
            return issubclass(sub, _RealDate)

    class _DatetimeMeta(_DateMeta):
        def __instancecheck__(cls, obj):
            return isinstance(obj, _RealDatetime)

        def __subclasscheck__(cls, sub):
            return issubclass(sub, _RealDatetime)

    class FakeDate(_RealDate, metaclass=_DateMeta):
        @classmethod
        def today(cls):
            return (_RealDatetime.now() + _offset()).date()

    class FakeDatetime(_RealDatetime, metaclass=_DatetimeMeta):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return _RealDatetime.now() + _offset()
            return _RealDatetime.now(tz) + _offset()

        @classmethod
        def today(cls):
            return _RealDatetime.now() + _offset()

        @classmethod
        def utcnow(cls):
            return _RealDatetime.utcnow() + _offset()

    _dt.date = FakeDate
    _dt.datetime = FakeDatetime
