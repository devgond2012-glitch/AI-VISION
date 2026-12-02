# Contributing

Thanks for your interest in Vision AI.

## Before opening a pull request

1. Open an issue first for substantial changes so the scope can be discussed.
2. Keep changes focused on the component being updated.
3. Do not include API credentials, `.env` files, local chat/memory data,
   private datasets, generated media, or machine-specific settings.
4. Describe the affected component, manual setup requirements, and tests run.

## Desktop checks

From `Vision/main folder`:

```powershell
python -m unittest discover -s automation -p "test_*.py"
```

For JavaScript edits, run `node --check` on the changed JavaScript file.

## Scope and compatibility

The desktop app, FastAPI service, Jarvis prototype, and Flutter client are
separate components with separate runtime requirements. State which component
your change affects, and do not claim screen capture or cloud-backed features
work unless they have been tested with their required configuration.

## Security reports

Do not publish vulnerabilities, credentials, or personal data in public
issues. Revoke exposed credentials immediately and use GitHub's private
vulnerability reporting if enabled for the repository.
