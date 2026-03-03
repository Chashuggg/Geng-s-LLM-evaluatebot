# coding=utf-8
import importlib


class ApiFactory(object):

    @staticmethod
    def create(api_type, name, **kwargs):
        type_path = api_type.lower()
        module = importlib.import_module('lib.api.impl.{}.{}'.format(type_path, type_path))
        cls = getattr(module, api_type.capitalize())

        return cls(name, **kwargs)
