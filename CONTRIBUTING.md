# Contributing

```bash
pip install -e ".[dev]"
pytest
```

**Wrong or missing finding?** Open an issue with the smallest Swift snippet that shows it. Replace real keys, names and paths with made-up ones.

**Adding an API to `SC001`**

1. Add it to `API_TABLE` in `swift_compat_lint/rules.py`.
2. Add a short sample to `SAMPLES` in `tests/test_api_table.py`.
3. Run `pytest tests/test_api_table.py` on a Mac with Xcode. It compiles the sample for the version you gave and the one before it, so a wrong version fails.

**Changing a rule**: add one case that must be reported and one that must not to `tests/test_edge_cases.py`.

中文 issue 和 PR 同样欢迎。
