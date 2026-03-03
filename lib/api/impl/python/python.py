# coding=utf-8
import importlib
import importlib.util
import os
import sys


class Python(object):

    def __init__(self, name, home, path, clazz, method, args):
        sys.path.append(home)

        self.clazz = clazz
        self.path_full = home + os.sep + path

        os.chdir(os.path.dirname(self.path_full))
        if self.clazz is None:
            self.module = self.import_module_from_path(name, self.path_full)
            self.method = "self.module." + method
        else:
            self.module = __import__(path[0:-3] if path.endswith(".py") else path)
            self.instance = getattr(self.module, clazz)(*args)
            self.method = getattr(self.instance, method)

    def call(self, *args):
        if self.clazz is None:
            return eval(self.method)(*args)
        else:
            return self.method(*args)

    @staticmethod
    def import_module_from_path(name, path):
        module_spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        return module
