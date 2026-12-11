# Central Skills workspace

- Use Python 3.11+ and the src-layout package structure.
- Keep runtime dependencies minimal; use the standard library for HTTP and TOML parsing.
- Preserve the therapist safety boundary: supportive wellness only, no diagnosis or clinical treatment claims.
- Preserve the therapist crisis response and do not call an external API for explicit crisis cues.
- Do not place secrets in source files or example configuration with real values.
- Run tests with `python -m unittest discover -s tests` before completing changes.
