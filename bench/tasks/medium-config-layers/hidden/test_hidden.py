import unittest

from appconf.loader import coerce_value, load_config
from appconf.merge import deep_merge
from appconf.schema import ConfigError


class HiddenConfig(unittest.TestCase):
    def test_deep_merge_nested_preserves_keys(self):
        base = {"db": {"pool": {"size": 2, "timeout": 5}, "host": "localhost"}, "debug": False}
        override = {"db": {"pool": {"timeout": 9}}}
        self.assertEqual(deep_merge(base, override),
                         {"db": {"pool": {"size": 2, "timeout": 9}, "host": "localhost"}, "debug": False})

    def test_deep_merge_replaces_lists_and_non_dicts(self):
        self.assertEqual(deep_merge({"items": [1, 2], "x": {"a": 1}}, {"items": [3], "x": 5}),
                         {"items": [3], "x": 5})
        self.assertEqual(deep_merge({"x": 5}, {"x": {"a": 1}}), {"x": {"a": 1}})

    def test_deep_merge_does_not_mutate_or_alias(self):
        base = {"db": {"host": "localhost", "ports": [1, 2]}, "debug": False}
        override = {"db": {"ports": [3]}}
        merged = deep_merge(base, override)
        self.assertEqual(base, {"db": {"host": "localhost", "ports": [1, 2]}, "debug": False})
        self.assertEqual(override, {"db": {"ports": [3]}})
        merged["db"]["host"] = "changed"
        merged["db"]["ports"].append(4)
        self.assertEqual(base["db"]["host"], "localhost")
        self.assertEqual(base["db"]["ports"], [1, 2])
        self.assertEqual(override["db"]["ports"], [3])

    def test_coerce_bool_values(self):
        for raw in ("true", "TRUE", "1", "Yes", " on "):
            self.assertIs(coerce_value(raw, "bool"), True)
        for raw in ("false", "0", "NO", "off"):
            self.assertIs(coerce_value(raw, "bool"), False)
        for raw in ("maybe", "", "2"):
            with self.assertRaises(ConfigError):
                coerce_value(raw, "bool")

    def test_coerce_int_strict(self):
        self.assertEqual(coerce_value(" +42 ", "int"), 42)
        self.assertEqual(coerce_value("-7", "int"), -7)
        for raw in ("4.0", "1_000", "abc", "", "0x10"):
            with self.assertRaises(ConfigError):
                coerce_value(raw, "int")

    def test_coerce_json_values(self):
        self.assertEqual(coerce_value('{"a": [1, 2]}', "json"), {"a": [1, 2]})
        self.assertEqual(coerce_value("5", "json"), 5)
        self.assertIsNone(coerce_value("null", "json"))
        with self.assertRaises(ConfigError):
            coerce_value("{bad", "json")

    def test_coerce_rejects_unknown_kind(self):
        with self.assertRaises(ConfigError):
            coerce_value("x", "float")

    def test_load_config_precedence_and_env_coercion(self):
        schema = {
            "name": {"kind": "str", "default": "svc"},
            "timeout": {"kind": "int", "default": 10},
            "debug": {"kind": "bool", "default": False},
            "limits": {"kind": "json", "default": {"max": 1}},
        }
        file_data = {"timeout": 30, "limits": {"max": 5}}
        environ = {"APP_TIMEOUT": "45", "APP_DEBUG": "yes", "OTHER_TIMEOUT": "99"}
        self.assertEqual(load_config(schema, file_data, environ),
                         {"name": "svc", "timeout": 45, "debug": True, "limits": {"max": 5}})

    def test_load_config_ignores_unrelated_env(self):
        schema = {"workers": {"kind": "int", "default": 2}}
        environ = {"APP_UNKNOWN": "1", "PATH": "/bin", "WORKERS": "9"}
        self.assertEqual(load_config(schema, None, environ), {"workers": 2})

    def test_load_config_rejects_unknown_file_key(self):
        schema = {"workers": {"kind": "int", "default": 2}}
        with self.assertRaises(ConfigError) as ctx:
            load_config(schema, {"worker": 3})
        self.assertIn("worker", str(ctx.exception))
        with self.assertRaises(ConfigError):
            load_config(schema, ["not", "a", "mapping"])

    def test_load_config_rejects_type_mismatch(self):
        schema = {"workers": {"kind": "int", "default": 2},
                  "debug": {"kind": "bool", "default": False}}
        for bad in ({"workers": "3"}, {"debug": 1}, {"workers": True}):
            with self.assertRaises(ConfigError) as ctx:
                load_config(schema, bad)
            self.assertTrue("workers" in str(ctx.exception) or "debug" in str(ctx.exception))

    def test_load_config_rejects_invalid_schema_default_and_kind(self):
        with self.assertRaises(ConfigError) as ctx:
            load_config({"workers": {"kind": "int", "default": "two"}})
        self.assertIn("workers", str(ctx.exception))
        with self.assertRaises(ConfigError) as ctx2:
            load_config({"debug": {"kind": "bool", "default": 1}})
        self.assertIn("debug", str(ctx2.exception))
        with self.assertRaises(ConfigError) as ctx3:
            load_config({"x": {"kind": "float", "default": 1.0}})
        self.assertIn("x", str(ctx3.exception))

    def test_load_config_required_and_env_satisfies(self):
        schema = {"token": {"kind": "str", "required": True},
                  "port": {"kind": "int", "default": 80}}
        with self.assertRaises(ConfigError) as ctx:
            load_config(schema)
        self.assertIn("token", str(ctx.exception))
        self.assertEqual(load_config(schema, environ={"APP_TOKEN": "abc"}), {"token": "abc", "port": 80})

    def test_load_config_does_not_alias_defaults_or_mutate_file(self):
        default = {"max": [1, 2]}
        schema = {"limits": {"kind": "json", "default": default}}
        file_data = {"limits": {"max": [3]}}
        config = load_config(schema, file_data)
        config["limits"]["max"].append(4)
        self.assertEqual(default, {"max": [1, 2]})
        self.assertEqual(file_data, {"limits": {"max": [3]}})
        again = load_config(schema)
        self.assertEqual(again["limits"], {"max": [1, 2]})

    def test_load_config_accepts_mapping_implementations(self):
        from collections import UserDict
        schema = UserDict({"timeout": {"kind": "int", "default": 10}})
        self.assertEqual(load_config(schema, UserDict({"timeout": 30})), {"timeout": 30})

    def test_load_config_invalid_env_names_key(self):
        schema = {"timeout": {"kind": "int", "default": 10}}
        with self.assertRaises(ConfigError) as ctx:
            load_config(schema, environ={"APP_TIMEOUT": "soon"})
        self.assertIn("timeout", str(ctx.exception))
