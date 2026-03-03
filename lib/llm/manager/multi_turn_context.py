import contextvars
import json


class MultiTurnContext(object):
    def __init__(self):
        self.context_vars = contextvars.ContextVar('multi_context', default=None)
        self.default_context = {}

    def put(self, attr_name, attr_value):
        context_dict = self.context_vars.get(self.default_context)
        if context_dict == self.default_context:
            self.context_vars.set(context_dict)
        context_dict[attr_name] = attr_value

    def get(self, attr_name):
        context_dict = self.context_vars.get(self.default_context)
        return None if attr_name not in context_dict else context_dict[attr_name]

    def reset(self):
        context_dict = self.context_vars.get({})
        context_dict.clear()

    def put_user_query(self, query):
        self.put("user_query", query)

    def get_user_query(self):
        return self.get("user_query")

    def reset_user_query(self):
        self.put("user_query", None)

    def put_session_id(self, session_id):
        self.put("session_id", session_id)

    def get_session_id(self):
        return self.get("session_id")

    def put_user_id(self, user_id):
        self.put("user_id", user_id)

    def get_user_id(self):
        return self.get("user_id")

    def put_chat_history(self, history):
        self.put("chat_history", history)

    def get_chat_history(self):
        return self.get("chat_history")

    def reset_chat_history(self):
        self.put("chat_history", None)

    def put_is_stream_response(self, streaming):
        self.put("stream_response", streaming)

    def get_is_stream_response(self):
        return self.get("stream_response")

    def put_stream_message_id(self, message_id):
        self.put("steam_message_id", message_id)

    def get_stream_message_id(self):
        return self.get("steam_message_id")

    def put_response_callback_handler(self, response_handler):
        self.put("response_callback_handler", response_handler)

    def get_response_callback_handler(self):
        return self.get("response_callback_handler")

    async def publish_response_token(self, token):
        formatted = default_stream_response_formatter(token, self.get_stream_message_id())
        handler = self.get_response_callback_handler()
        if handler is not None:
            await handler.on_new_token(formatted)
        return formatted

def default_stream_response_formatter(response, response_id=None):
    text = json.dumps({
        "text": response,
        "message_id": response_id
    })
    return f'data:{text}\n'

context = MultiTurnContext()
