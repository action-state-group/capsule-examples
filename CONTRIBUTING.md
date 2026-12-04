# Contributing

Thank you for improving these examples.

## Sign your commits (DCO)

Every commit must carry a `Signed-off-by:` line certifying the
[Developer Certificate of Origin](https://developercertificate.org/). Git adds
it for you:

```sh
git commit -s
```

The line must match the commit's author name and email. To add it to commits
you already made, run `git rebase --signoff main` and push again.

## Before you open a pull request

- Keep every example runnable with one documented command from a fresh
  virtual environment, and ending by verifying what it sealed.
- Use only fictitious names and data. Amounts are decimal strings, never
  floats.
- Run the full check, which is what CI runs:

  ```sh
  sh .github/scripts/check-all.sh
  ```

By contributing you agree that your contribution is licensed under Apache-2.0.
