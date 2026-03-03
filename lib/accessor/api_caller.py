# coding=utf-8

from lib.api.api_factory import ApiFactory


class ApiCaller(object):

    def __init__(self, api_source):
        self.api_source = api_source
        self.api_type = api_source['type']

        setting = api_source[self.api_type]
        self.api = ApiFactory.create(self.api_type, **setting)

    def call(self, weight, questions, correct_questions):
        return self.api.call(weight, questions, correct_questions)

    def other_call(self, prompt):
        return self.api.call(prompt)