import datetime
import unittest
import urllib.parse
from unittest import mock

import requests

from sdkgen import ApiKey, OAuth2, Parser, MemoryTokenStore
from sdkgen.authenticator import ApiKeyAuthenticator, OAuth2Authenticator


def token_response(content: bytes) -> requests.Response:
    response = requests.Response()
    response.status_code = 200
    response._content = content
    return response


class TestAuthenticator(unittest.TestCase):
    def test_path_is_escaped(self):
        url = Parser("https://api.acme.com").url("/foo/:bar", {"bar": "a/b c?d#e"})

        self.assertEqual("https://api.acme.com/foo/a%2Fb%20c%3Fd%23e", url)

    def test_datetime_with_timezone(self):
        value = datetime.datetime(2024, 1, 1, tzinfo=datetime.timezone.utc)

        self.assertEqual({"date": "2024-01-01T00:00:00+00:00"}, Parser.query({"date": value}))

    def test_api_key_in_query(self):
        request = requests.Request("GET", "https://api.acme.com/foo?page=1").prepare()

        ApiKeyAuthenticator(ApiKey("secret", "key", "query"))(request)

        self.assertEqual("https://api.acme.com/foo?page=1&key=secret", request.url)
        self.assertNotIn("key", request.headers)

    def test_redirect_url(self):
        url = self.new_authenticator(None).build_redirect_url("https://app.acme.com", ["foo", "bar"], "state")
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)

        self.assertEqual(["foo bar"], query["scope"])

    def test_access_token(self):
        authenticator = self.new_authenticator(MemoryTokenStore())
        responses = [
            token_response(b'{"access_token": "first", "refresh_token": "refresh", "expires_in": 3600}'),
            token_response(b'{"access_token": "second", "expires_in": 3600}'),
        ]

        with mock.patch.object(requests.Session, "post", side_effect=responses) as post:
            # the token is fetched once and then taken from the store
            self.assertEqual("first", authenticator.get_access_token())
            self.assertEqual("first", authenticator.get_access_token())

            # a token which expires soon is refreshed
            self.assertEqual("second", authenticator.get_access_token(True, 7200))

        self.assertEqual(2, post.call_count)
        self.assertEqual("refresh_token", post.call_args.kwargs["data"]["grant_type"])
        self.assertEqual("refresh", authenticator.token_store.get().refresh_token)

    def test_access_token_without_store_and_expiration(self):
        authenticator = self.new_authenticator(None)

        with mock.patch.object(requests.Session, "post", return_value=token_response(b'{"access_token": "foo"}')) as post:
            self.assertEqual("foo", authenticator.get_access_token())
            self.assertEqual("foo", authenticator.get_access_token())

        self.assertEqual(1, post.call_count)

    def new_authenticator(self, token_store) -> OAuth2Authenticator:
        return OAuth2Authenticator(OAuth2("id", "secret", "https://api.acme.com/token", "https://api.acme.com/auth", token_store, []))


if __name__ == '__main__':
    unittest.main()
