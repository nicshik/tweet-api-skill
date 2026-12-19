import io
import json
import os
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import twitterapi_fetch  # noqa: E402


def response(**payload):
    return io.BytesIO(json.dumps(payload).encode())


@mock.patch.dict(os.environ, {"TWITTERAPI_IO_KEY": "old", "BLIPBIRD_API_KEY": "new"}, clear=True)
@mock.patch("urllib.request.urlopen")
class LookupTests(unittest.TestCase):
    def run_lookup(self, *args):
        argv = ["fetch", "--provider", "blipbird", "--input", "123", *args]
        with mock.patch.object(sys, "argv", argv), mock.patch("sys.stdout", io.StringIO()) as out, \
                mock.patch("sys.stderr", io.StringIO()) as err:
            code = twitterapi_fetch.main()
        return code, out.getvalue(), err.getvalue()

    def test_auto_falls_back_only_after_article_miss(self, open_url):
        open_url.side_effect = [
            response(status="error", message="article not found"),
            response(status="success", tweets=[{"id": "123"}]),
        ]
        code, out, err = self.run_lookup()
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["source"], "blipbird")
        requests = [call.args[0] for call in open_url.call_args_list]
        self.assertEqual([req.full_url for req in requests], [
            "https://api.blipbird.com/twitter/article?tweet_id=123",
            "https://api.blipbird.com/twitter/tweets?tweet_ids=123",
        ])
        for req in requests:
            self.assertEqual(req.get_method(), "GET")
            self.assertEqual(req.get_header("X-api-key"), "new")
            self.assertNotIn("X-api-key", req.headers)

    def test_explicit_article(self, open_url):
        open_url.return_value = response(status="success", article={"title": "Draft"})
        code, out, err = self.run_lookup("--mode", "article")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["article"]["title"], "Draft")
        open_url.assert_called_once()

    def test_no_cross_provider_key_fallback(self, open_url):
        del os.environ["BLIPBIRD_API_KEY"]
        for args in ([], ["--api-key", "legacy"]):
            self.assertEqual(self.run_lookup(*args)[0], 1)
        open_url.assert_not_called()

    def test_credit_failure_stops_auto(self, open_url):
        open_url.side_effect = urllib.error.HTTPError("https://api.blipbird.com", 402, "credit", {}, io.BytesIO())
        code, _, err = self.run_lookup()
        self.assertEqual(code, 1)
        self.assertIn("402", err)
        open_url.assert_called_once()
