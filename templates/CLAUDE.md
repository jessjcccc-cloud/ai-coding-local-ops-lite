# CLAUDE.md — Project Operating Guide

## Architecture & Principles
- Keep modules small, pure, and testable offline without paid APIs.
- Preserve backwards compatibility on public CLI flags, CSV headers, and JSON schemas.
- Use exact `Decimal` arithmetic for currency and token-cost calculations.

## Common Commands
```bash
# Run full unit & CLI regression tests
python3 -m unittest discover -s tests -v

# Check CLI help flags (must exit 0)
python3 tools/ai_cost_tracker.py --help
python3 tools/log_anomaly_analyzer.py --help
python3 tools/git_release_checker.py --help
```

## Change & Release Discipline
1. Inspect existing tests before changing behavior.
2. Add a regression test for every bug fix.
3. Follow Conventional Commits (`feat:`, `fix:`, `perf:`, `docs:`, `chore:`).
4. Run `git status` and secret checks before tagging or releasing.
