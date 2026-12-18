# Contributing

Thanks for helping. Junior is early; small, focused changes are easiest to review.

- Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) first. New features go in `app/features/<name>.py` +
  `app/static/feat-<name>.js` rather than in `server.py` / `index.html`.
- No personal data in code: names, hostnames, paths and channels belong in `config.json` (gitignored). Add a neutral
  default to `app/jrconfig.py` and `config.example.json`.
- Keep the server stdlib-only. New Python dependencies go in `requirements.txt` with their licence in `LICENSES.md`.
  No GPL code, no model weights, no Remotion in the core.
- Never put the app token in a URL. Escape anything the model wrote before it reaches `innerHTML`.
- Changes to `guard/` need a test case showing what is now blocked or allowed.
- Run `app/tools/check.sh` and `python3 app/supervisor.py selftest` before opening a pull request.
- Numbers in docs (speed, eval scores) must come from a run you can point to; otherwise write TODO.

By contributing you agree that your contribution is licensed under the Apache License 2.0.
