Config loading is wrong when defaults, file values and environment overrides are combined. Complete the layered configuration package in `appconf/`.

Relevant API (keep `appconf.schema.KINDS` and `ConfigError`):
- `appconf.merge.deep_merge(base, override)` returns a new dict with `override` merged over `base`. Nested dicts merge recursively; any other value (including lists) replaces the value on the other side. Inputs must not be mutated or aliased by the result.
- `appconf.loader.coerce_value(raw, kind)` converts a string for `kind`:
  - `str`: unchanged.
  - `int`: optional surrounding whitespace and an optional leading `+`/`-`, decimal digits only (no underscores, decimals or hex); returns `int`.
  - `bool`: case-insensitive trimmed `true`/`1`/`yes`/`on` -> `True`; `false`/`0`/`no`/`off` -> `False`.
  - `json`: parsed with `json.loads` (any JSON value).
  - Anything else or an unknown kind raises `ConfigError`.
- `appconf.loader.load_config(schema, file_data=None, environ=None, prefix="APP_")`:
  - `schema` maps config keys to `{"kind": <kind>, "default": <value>?, "required": <bool>?}`. Unknown kinds or defaults that do not match the declared kind raise `ConfigError` naming the key.
  - Start with deep-copied defaults. `file_data`, when present, must be a mapping containing only schema keys whose values already match the declared kind (`int` excludes `bool`); otherwise raise `ConfigError` naming the key.
  - Then apply environment overrides: for each schema key present in `environ` as `prefix + KEY.upper()`, coerce its string value; invalid values raise `ConfigError` naming the key. Environment entries unrelated to the schema are ignored.
  - Missing required keys raise `ConfigError` naming the key. The returned config must not alias schema defaults or `file_data`.
