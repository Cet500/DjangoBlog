# DjangoBlog

DjangoBlog is a reusable Django application with a portable content pipeline.
The core Python modules also work in tools that do not initialise Django.

See the [integration guide](docs/integration.md) for existing projects and the marker reference.

## Development

Use Python 3.12 or later. Run these commands from a checkout.

```sh
uv venv
uv pip install -e ".[django,tags]"
uv run --no-sync python -m unittest discover -s tests
```

See [LICENSE](LICENSE) for the MIT licence.
