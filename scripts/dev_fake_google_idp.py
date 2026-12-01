# -*- coding: utf-8 -*-
"""
本地假 Google IdP（仅开发用，不要部署到线上）

用来在没有真实 Google 凭据时跑通 /account/google 的整条链路：
    python scripts/dev_fake_google_idp.py
然后在另一个终端用环境变量把站点指向它：
    GOOGLE_AUTH_URL=http://127.0.0.1:9000/authorize
    GOOGLE_TOKEN_URL=http://127.0.0.1:9000/token
    GOOGLE_USERINFO_URL=http://127.0.0.1:9000/userinfo
    GOOGLE_CLIENT_ID=test-client  GOOGLE_CLIENT_SECRET=test-secret

它只认 code=fake-auth-code + test-client/test-secret，返回固定用户。
"""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

PROFILE = {
    'sub': os.environ.get('FAKE_SUB', '104729000000000000001'),
    'email': os.environ.get('FAKE_EMAIL', 'alice.wong@example.com'),
    'email_verified': True,
    'name': os.environ.get('FAKE_NAME', 'Alice Wong'),
    'picture': 'https://lh3.googleusercontent.com/a/example-avatar',
    'locale': 'en',
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print('[idp]', fmt % args, flush=True)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/authorize':
            query = parse_qs(parsed.query)
            redirect_uri = (query.get('redirect_uri') or [''])[0]
            state = (query.get('state') or [''])[0]
            location = '%s?code=fake-auth-code&state=%s&scope=openid+email+profile' % (
                redirect_uri, state)
            self.send_response(302)
            self.send_header('Location', location)
            self.end_headers()
            return

        if parsed.path == '/userinfo':
            body = json.dumps(PROFILE).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == '/token':
            length = int(self.headers.get('Content-Length') or 0)
            raw = self.rfile.read(length).decode()
            form = parse_qs(raw)
            ok = (form.get('code') == ['fake-auth-code']
                  and form.get('client_id') == ['test-client']
                  and form.get('client_secret') == ['test-secret'])
            body = json.dumps({
                'access_token': 'fake-access-token',
                'token_type': 'Bearer',
                'expires_in': 3600,
                'id_token': 'fake',
            } if ok else {'error': 'invalid_grant'}).encode()
            self.send_response(200 if ok else 400)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_error(404)


if __name__ == '__main__':
    HTTPServer(('127.0.0.1', 9000), Handler).serve_forever()
