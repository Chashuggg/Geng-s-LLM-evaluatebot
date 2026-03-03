# coding=utf-8

import requests


class Http(object):

    def __init__(self, name, request_url, request_headers):
        self.name = name
        self.request_url = request_url
        self.request_headers = request_headers

    def call(self, request_body):
        res = requests.post(url=self.request_url, data=request_body, headers=self.request_headers)
        if res.status_code == 200:
            return res.text
        else:
            raise RuntimeError(f"got status_code={res.status_code} when call {self.request_url} with {request_body}")
