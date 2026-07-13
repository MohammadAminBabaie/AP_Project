# Contributing to WebWrangler

Thank you for your interest in contributing! This document provides guidelines for setting up a development environment, coding standards, and the pull request process.

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
  - [Fork & Clone](#fork--clone)
  - [Dev Environment Setup](#dev-environment-setup)
  - [Verify Setup](#verify-setup)
- [Development Guidelines](#development-guidelines)
  - [Code Style](#code-style)
  - [Type Hints & Docstrings](#type-hints--docstrings)
  - [Modular Design](#modular-design)
  - [Dependency Policy](#dependency-policy)
  - [Logging](#logging)
- [Testing](#testing)
  - [Running Tests](#running-tests)
  - [Adding Tests](#adding-tests)
- [Pull Request Process](#pull-request-process)
- [Issue Reporting](#issue-reporting)
- [License](#license)

---

## Code of Conduct

This project is committed to providing a welcoming, inclusive environment. Be respectful, constructive, and considerate in all interactions.

---

## Getting Started

### Fork & Clone

1. Fork the repository on GitHub.
2. Clone your fork:

   ```bash
   git clone https://github.com/your-username/webwrangler.git
   cd webwrangler
   ```

3. Add the upstream remote:

   ```bash
   git remote add upstream https://github.com/original-owner/webwrangler.git
   ```

### Dev Environment Setup

1. **Python requirement:** 3.10 or later. Verify with:

   ```bash
   python --version
   ```

2. **Create a virtual environment:**

   ```bash
   python -m venv venv
   ```

   Activate it:

   | Platform | Command |
   |---|---|
   | Linux / macOS | `source venv/bin/activate` |
   | Windows (CMD) | `venv\Scripts\activate.bat` |
   | Windows (PowerShell) | `venv\Scripts\Activate.ps1` |

3. **Install optional test/lint dependencies** (not required for core functionality, but helpful during development):

   ```bash
   pip install beautifulsoup4
   ```

   *Note: The project has zero runtime dependencies. `beautifulsoup4` is only needed if you want to test the alternative parser strategy.*

### Verify Setup

Run the test suite to confirm everything works:

```bash
python test_examples.py
```

All 84 tests must pass before you begin development.

---

## Development Guidelines

### Code Style

- Follow **[PEP 8](https://peps.python.org/pep-0008/)**.
- Maximum line length: **100 characters**.
- Use 4 spaces for indentation (no tabs).
- Use meaningful, descriptive names. Avoid single-letter variable names except in tight loops (`for i in range(n)`) or mathematical contexts.
- Prefer explicit over implicit. Avoid `*` imports (`from module import *`).

### Type Hints & Docstrings

- **Every function and method must have type hints** for all parameters and return values.
- **Every module, class, and function must have a docstring** explaining its purpose, parameters, and return value.

  ```python
  def fetch_page(url: str, timeout: int = 10) -> str:
      """Download a URL and return its HTML content.

      Parameters
          url: Fully qualified URL to fetch.
          timeout: Request timeout in seconds (default 10).

      Returns
          Raw HTML as a string, decoded using the server's charset
          or falling back to UTF-8.

      Raises
          urllib.error.URLError: On network or DNS failure.
      """
      ...
  ```

- Use Google-style or NumPy-style docstrings (consistent with the existing code).
- Inline comments should explain **why**, not **what**. The code should make the "what" obvious.

### Modular Design

- **One file, one responsibility.** The existing modules are:
  - `crawler.py` — crawling orchestration and security validation
  - `parser.py` — HTML extraction strategies
  - `factory.py` — content-based page classification
  - `models.py` — page data classes
  - `analytics.py` — graph modelling and PageRank
  - `organizer.py` — file persistence
  - `logger.py` — logging configuration
  - `main.py` — CLI entry point

  New functionality should be added to an appropriate existing module or introduced as a new module if it crosses a responsibility boundary.

- **Do not create circular imports.** The current dependency order is:

  ```
  logger  →  (no internal deps)
  parser  →  (stdlib only)
  models  →  parser
  factory →  models, parser
  crawler →  parser, factory, logger
  analytics → (stdlib only)
  organizer → logger
  main    →  crawler, analytics, organizer, logger
  ```

### Dependency Policy

- **Core functionality must use only the Python standard library.** No `pip install` required for the crawler to run.
- External packages (e.g., `beautifulsoup4`) are permitted **only as optional strategies** behind an abstraction layer (the `ParseStrategy` ABC). They must never be required imports at the top of a core module—import them lazily inside the method body.

  ```python
  # Good — lazy import inside the method
  def get_title(self, html: str) -> str:
      from bs4 import BeautifulSoup  # optional dependency
      ...
  ```

  ```python
  # Bad — top-level import makes the dependency mandatory
  from bs4 import BeautifulSoup
  ```

### Logging

- Use the project's `get_logger()` function, not `print()`.
- Every module creates its own logger at the top level:

  ```python
  from logger import get_logger
  log = get_logger("module_name")
  ```

- Log levels:
  - `DEBUG`: Detailed diagnostic information (e.g., individual link processing)
  - `INFO`: High-level progress (e.g., page crawled, robots.txt loaded)
  - `WARNING`: Recoverable issues (e.g., robots.txt unreachable)
  - `ERROR`: Failures that skip a single page (e.g., HTTP 404)
  - `CRITICAL`: Unrecoverable failures (should be rare)

---

## Testing

### Running Tests

```bash
python test_examples.py
```

Output:

```
============================================================
RESULTS: 84 passed, 0 failed, 84 total
============================================================
```

All tests must pass before submitting a pull request. There is **no excuse for failing tests**—if your change legitimately alters behaviour, update the affected tests accordingly.

### Adding Tests

When adding new functionality:

1. Add test functions to `test_examples.py` following the existing pattern (`def test_<module>_<scenario>() -> None`).
2. Use the `section()` and `check()` helpers for clean output.
3. **Never make network calls in tests.** Use synthetic HTML strings.
4. If your change touches multiple modules, add an integration test at the bottom of the file.

Example:

```python
def test_factory_custom_keyword() -> None:
    """Factory respects a custom product keyword."""
    section("Factory — custom keyword")

    factory = PageFactory()
    html = '<html><body><p>sale: $10</p></body></html>'
    page = factory.create("https://example.com/item", html, 0)
    check("not product without 'price' keyword", page.page_type != "product")
```

---

## Pull Request Process

1. **Create a feature branch:**

   ```bash
   git checkout -b feat/my-descriptive-name
   ```

   Branch naming convention:
   - `feat/...` — new feature
   - `fix/...` — bug fix
   - `refactor/...` — code restructuring
   - `docs/...` — documentation changes
   - `chore/...` — tooling, CI, configuration

2. **Make your changes.** Keep commits small and atomic.

3. **Run the full test suite** and ensure all tests pass:

   ```bash
   python test_examples.py
   ```

4. **Commit your changes** using conventional commits:

   ```
   feat: add support for custom product keyword configuration
   fix: handle empty <title> tag without crashing
   refactor: extract link normalisation into static method
   ```

5. **Push your branch:**

   ```bash
   git push origin feat/my-descriptive-name
   ```

6. **Open a pull request** against the `main` branch.

   Your PR description should:
   - Describe what the change does and why.
   - Include reproduction steps if fixing a bug.
   - Mention any new tests added.
   - Include sample output or screenshots if the change is user-visible.

7. **Address review feedback.** Maintainers may request changes before merging.

8. **Merge.** Once approved, a maintainer will squash-merge your PR.

---

## Issue Reporting

When opening an issue, please include:

- **Python version** (`python --version`)
- **Operating system**
- **Full command used** (redact sensitive URLs)
- **Expected behaviour** vs **actual behaviour**
- **Full error output** (including traceback and log lines)
- **Steps to reproduce** with a minimal example if possible

---

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](LICENSE) that covers this project.
