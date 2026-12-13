"""The behaviour which is tested here is identical in all SDKgen client libraries"""
import tempfile
import unittest
import urllib.parse
from unittest import mock

import requests

from sdkgen import ApiKey, OAuth2, Parser, MemoryTokenStore, FileTokenStore, InvalidAccessTokenException, \
    AccessTokenRequestException
from sdkgen.access_token import AccessToken
from sdkgen.authenticator import OAuth2Authenticator


def token_response(content: bytes, status: int = 200) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = content
    return response


def authenticator(url: str = "https://api.acme.com/auth?tenant=1") -> OAuth2Authenticator:
    return OAuth2Authenticator(OAuth2("id", "secret", "https://api.acme.com/token", url, MemoryTokenStore(), ["a", "b"]))


class TestParity(unittest.TestCase):
    def test_query(self):
        query = Parser.query({"float": 13.0, "list": ["a", "b"], "empty": "", "missing": None})

        self.assertEqual({"float": "13", "list": "a,b", "empty": ""}, query)

    def test_redirect_url_uses_configured_scopes(self):
        url = authenticator().build_redirect_url("", [], "")
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)

        self.assertEqual(1, url.count("?"))
        self.assertEqual(["1"], query["tenant"])
        self.assertEqual(["a b"], query["scope"])

    def test_token_without_lifetime_is_reused(self):
        with mock.patch.object(requests.Session, "post", return_value=token_response(b'{"access_token": "first"}')) as post:
            instance = authenticator()

            self.assertEqual("first", instance.get_access_token())
            self.assertEqual("first", instance.get_access_token())
            self.assertEqual(1, post.call_count)

    def test_token_which_expires_soon_is_replaced(self):
        responses = [token_response(b'{"access_token": "first", "expires_in": 60}'),
                     token_response(b'{"access_token": "second", "expires_in": 3600}')]

        with mock.patch.object(requests.Session, "post", side_effect=responses):
            instance = authenticator()

            self.assertEqual("first", instance.get_access_token())
            self.assertEqual("second", instance.get_access_token())

    def test_token_errors(self):
        for content in [b"<html>", b"{}"]:
            with mock.patch.object(requests.Session, "post", return_value=token_response(content)):
                self.assertRaises(InvalidAccessTokenException, authenticator().get_access_token)

        with mock.patch.object(requests.Session, "post", side_effect=requests.ConnectionError("refused")):
            self.assertRaises(AccessTokenRequestException, authenticator().get_access_token)

    def test_file_token_store(self):
        with tempfile.TemporaryDirectory() as directory:
            store = FileTokenStore(directory)
            self.assertIsNone(store.get())

            store.persist(AccessToken(access_token="first", expires_in=60))
            self.assertEqual("first", store.get().access_token)

            store.remove()
            self.assertIsNone(store.get())


if __name__ == "__main__":
    unittest.main()
