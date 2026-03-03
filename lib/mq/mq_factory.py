# coding=utf-8
import importlib


class MqFactory(object):

    @staticmethod
    def create(name, url, topic, has_producer):
        path_name = name.lower()
        module = importlib.import_module('lib.mq.impl.{}.{}'.format(path_name, path_name))
        cls = getattr(module, name.capitalize())

        return cls(url, topic, has_producer)
