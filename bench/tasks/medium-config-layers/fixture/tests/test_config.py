import unittest

from appconf.loader import coerce_value, load_config
from appconf.merge import deep_merge


class VisibleConfig(unittest.TestCase):
    def test_flat_merge(self):
        self.assertEqual(deep_merge({"a": 1}, {"a": 2, "b": 3}), {"a": 2, "b": 3})

    def test_int_and_str_coercion(self):
        self.assertEqual(coerce_value("42", "int"), 42)
        self.assertEqual(coerce_value("hello", "str"), "hello")

    def test_defaults_and_file_override(self):
        schema = {"name": {"kind": "str", "default": "app"},
                  "workers": {"kind": "int", "default": 2, "required": True}}
        self.assertEqual(load_config(schema, {"workers": 4}), {"name": "app", "workers": 4})

    def test_environment_int_override(self):
        schema = {"workers": {"kind": "int", "default": 2}}
        self.assertEqual(load_config(schema, None, {"APP_WORKERS": "5"}), {"workers": 5})
