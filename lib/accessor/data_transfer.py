# coding=utf-8
from lib.mq.mq_factory import MqFactory


class DataTransfer(object):

    def __init__(self, data_source, has_publisher):
        self.data_source = data_source
        self.source_type = data_source['type']
        if self.source_type == 'mq':
            setting = data_source['mq']
            self.accessor = MqFactory.create(setting['type'], setting['url'], setting['topic'], has_publisher)

    def publish(self, data):
        self.accessor.publish(data)

    def listen(self, group, action):
        self.accessor.listen(group, action)

    def stop(self):
        self.accessor.stop()
