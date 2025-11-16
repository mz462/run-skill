# Contributing to Run-Skill

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## Getting Started

1. Fork the repository
2. Clone your fork locally
3. Create a feature branch
4. Make your changes
5. Test your changes
6. Submit a pull request

## Development Setup

```bash
# Clone your fork
git clone https://github.com/YOUR_USERNAME/run-skill.git
cd run-skill

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install development dependencies
pip install pytest pytest-cov black flake8
```

## Code Style

- **Python:** Follow PEP 8 style guidelines
- **Line length:** 100 characters max
- **Docstrings:** Use Google-style docstrings
- **Type hints:** Use where beneficial

Format code before committing:

```bash
black scripts/
```

## Testing

Run tests before submitting:

```bash
pytest tests/ -v
```

Add tests for new features:

```python
# tests/test_new_feature.py
def test_new_feature():
    """Test description"""
    # Your test code
    assert result == expected
```

## Commit Messages

Use clear, descriptive commit messages:

```
feat: Add VO2 max trend analysis
fix: Correct pace calculation for elevation
docs: Update Claude Desktop setup guide
test: Add tests for training plan phases
```

Prefixes:
- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation only
- `test:` - Adding or updating tests
- `refactor:` - Code refactoring
- `perf:` - Performance improvement
- `chore:` - Maintenance tasks

## Pull Request Process

1. **Update documentation** - If you change APIs or add features
2. **Add tests** - For new functionality
3. **Update CHANGELOG** - Describe your changes
4. **Follow code style** - Run `black` before committing
5. **One feature per PR** - Keep PRs focused
6. **Describe your changes** - Write a clear PR description

### PR Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Documentation update
- [ ] Performance improvement

## Testing
How did you test this?

## Checklist
- [ ] Code follows style guidelines
- [ ] Tests added/updated
- [ ] Documentation updated
- [ ] All tests passing
```

## Areas for Contribution

### High Priority

- **FIT file parser improvements** - Better handling of advanced metrics
- **Training plan templates** - Pre-built plans for common race distances
- **Performance visualizations** - Charts and graphs
- **Mobile app integration** - Export formats for popular apps

### Good First Issues

- **Documentation improvements** - Fix typos, clarify instructions
- **Example scripts** - Add usage examples
- **Unit tests** - Increase test coverage
- **Error handling** - Improve error messages

### Advanced Features

- **Real-time analysis** - Live workout tracking
- **Weather integration** - Temperature/wind impact on performance
- **Route analysis** - Elevation profiles, segment times
- **Social features** - Share runs, compare with friends

## Code Organization

```
run-skill/
├── scripts/          # Core functionality
│   ├── parsers/     # File format parsers
│   ├── db_manager.py
│   ├── run_analyzer.py
│   └── ...
├── tests/           # Test suite
├── data/            # Local data (gitignored)
└── docs/            # Additional documentation
```

## Database Changes

If you modify the database schema:

1. **Create migration script** in `scripts/migrations/`
2. **Update `db_manager.py`** with new methods
3. **Document changes** in SKILL.md
4. **Add tests** for new database operations

Example migration:

```python
# scripts/migrations/002_add_weather_table.py
def upgrade(conn):
    conn.execute("""
        CREATE TABLE weather (
            run_id INTEGER,
            temperature_f REAL,
            humidity REAL,
            wind_speed_mph REAL
        )
    """)

def downgrade(conn):
    conn.execute("DROP TABLE weather")
```

## Questions?

- **GitHub Discussions** - For general questions
- **GitHub Issues** - For bugs and feature requests
- **Pull Requests** - For code contributions

## Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- Focus on the code, not the person
- Help others learn and grow

## License

By contributing, you agree that your contributions will be licensed under the MIT License.

Thank you for making Run-Skill better! 🏃‍♂️💨
