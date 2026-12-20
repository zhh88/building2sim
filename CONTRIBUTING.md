# Contributing to building2sim

Thank you for considering a contribution. Contributions are welcome, but public
code access does not make private customer data or third-party material public.

## Before submitting

1. Read `OPEN_SOURCE_SCOPE.md`, `TRADEMARKS.md`, and `CLA.md`.
2. Sign off each commit with `git commit -s` (Developer Certificate of Origin).
3. For Your first contribution, add Your row to `CLA-SIGNATURES.md` in the same
   pull request. External Contributions are not merged until the CLA is
   recorded. If You contribute for an employer, contact the maintainers first.
4. Do not include customer drawings, IFC files, point clouds, personal data,
   credentials, or data You cannot license. Only add public fixtures with a
   recorded source and license.
5. Keep pull requests focused. Describe the input, output, and failure behavior.

## Quality bar

- Run the test suite before opening a pull request:

  ```bash
  cd tools_src
  python -m unittest discover -s tests -v
  ```

- Add a regression test for every bug fix and a failure-path test for every
  validator change.
- New commands must define exit codes, deterministic JSON output, a versioned
  input/output schema, and a license-compatible standalone distribution plan.
- A validator must never report a successful pass for unchecked or degenerate
  geometry. Prefer an explicit rejection or an `unverified` result.
- Do not copy code from another repository unless its license is compatible,
  the source is recorded, and attribution is preserved.

## Review and licensing

Accepted code, documentation, and data fixtures are distributed under
Apache-2.0 unless a separate written agreement says otherwise. The Project
Owner may also offer commercial licenses for the project and future modules
under the terms of `CLA.md`.
