# Publishing

## Before release

1. Confirm ownership of the `central-skills` PyPI project name.
2. Create a GitHub repository and add a trusted publisher for this package.
3. Configure a protected `pypi` environment in GitHub Actions.
4. Update version metadata in `pyproject.toml` and `src/central_skills/__init__.py`.
5. Run all tests and build the distributions.
6. Create a GitHub Release matching the package version.

## Run locally

```bash
python -m pip install --upgrade build twine
python -m unittest discover -s tests
python -m build
python -m twine check dist/*
```

## GitHub trusted publishing

In PyPI:

1. Open the project publishing settings.
2. Add a new GitHub trusted publisher.
3. Use the repository owner, repository name, workflow `publish.yml`, and environment `pypi`.

In GitHub:

1. Create an environment named `pypi`.
2. Optionally require a maintainer approval rule.
3. Publish a GitHub Release.

The release workflow uses OpenID Connect and should not use a stored PyPI token.

## Customer verification

After publishing:

```bash
python -m pip install --upgrade central-skills
central-skills --help
```

Verify a no-API interaction:

```bash
central-skills therapist --message "I want to hurt myself"
```
