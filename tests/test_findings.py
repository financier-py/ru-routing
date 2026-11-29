import unittest

from tools.findings import clean, verdicts


class CleanTest(unittest.TestCase):
    def test_drops_what_other_lists_cover(self):
        broken = {"site.ua", "a.blocked.com", "fresh.com", "x.fresh.com", "ad.tracker.net", "full:b.cloudfront.net"}
        kept, _ = clean(broken, set(), cover={"ua", "blocked.com"}, ads={"ad.tracker.net"})
        self.assertEqual(kept, {"fresh.com", "full:b.cloudfront.net"})

    def test_broken_beats_working(self):
        kept, working = clean({"fresh.com"}, {"fresh.com", "cdn.fresh.com"}, cover=set(), ads=set())
        self.assertEqual((kept, working), ({"fresh.com"}, {"cdn.fresh.com"}))


class VerdictsTest(unittest.TestCase):
    def test_a_url_does_not_hide_a_broken_page(self):
        ok = {"status": 200, "bytes": 50000, "error": None, "stage": None}
        stall = {"status": None, "bytes": 16000, "error": "TimeoutError", "stage": "body"}
        home = {"claude.ai": {"host": "claude.ai", **stall},
                "https://claude.ai/login": {"host": "https://claude.ai/login", **ok}}
        abroad = {h: {"host": h, **ok} for h in home}
        self.assertEqual(verdicts(home, abroad), {"claude.ai": "throttled"})


if __name__ == "__main__":
    unittest.main()
