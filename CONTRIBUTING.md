# Contributing to AutoConnect

Thank you for your interest in contributing to AutoConnect.

## Guidelines

1. **Inspect existing implementations** before adding new code.
2. **Preserve backward compatibility** with existing `WiFiAgent` application data directories, `WiFi Agent` OS credential-vault entries, and login-time startup tasks.
3. **Never introduce authentication bypass mechanisms** or weaken TLS/security defaults.
4. **Never commit credentials, secrets, `.env` files, or plaintext passwords.**
5. **Every bug fix requires regression coverage** using mocked network services and isolated temporary directories.

## Local Development Setup

Requires Python **3.10+**.

```bash
python -m pip install -r requirements.txt -r packaging/requirements-build.txt
```

## Running Tests & Checks

```bash
# Automated unit, integration, and headless UI smoke tests
python -m unittest discover -s tests -v

# Bytecode compilation check
python -m compileall -q autoconnect wifi_agent.py install.py packaging/generate_assets.py tests

# Mocked performance benchmark
python scripts/benchmark.py
```

## Pull Request Process

1. Create a descriptive branch from `main`.
2. Keep commits focused and well-described.
3. Ensure all tests and CI checks pass before requesting review.
4. Update relevant documentation under `docs/` when behavior changes.
