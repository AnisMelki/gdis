# Development
This document explains how to set up a development environment to contribute to *daily-gdis-hub*.

## Project Structure

```
src/
├── main.py                         # Driver of logic
├── prompt.py                       # LLM prompt logic
├── webscrape.py                    # GitHub API interactions
├── templates
    ├── population_group.jinja  # Prompt template
    ├── taxonomy.json           # Client provided taxonomy
```

## Setting up a virtual environment
1. Clone the repository:
   ```bash
   git clone https://gitlab.k8s.cloud.statcan.ca/bptas/llm/daily-gdis-hub.git
   cd daily-gdis-hub
   ```

2. Install dependencies:
   ```bash
   pip install -e .
   ```

   Or using uv (recommended):
   ```bash
   uv sync
   ```

3. Generate pre-commit hook in .git/hooks/pre-commit.
```bash
pre-commit install
   ```

## Branch Naming
Branches follow the scheme: `type-number-summary`

Examples:
- `feature-1-add-random-fill`
- `bugfix-2-fix-date-conversion`
- `doc-3-update-readme`

Accepted types:
- `feature`: New functionality
- `bugfix`: Bug fixes
- `doc`: Documentation updates