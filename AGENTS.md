# Development rules

- Preserve working functionality when making changes.
- Prefer small, incremental modifications over broad rewrites.
- Avoid unnecessary refactoring or infrastructure.
- Keep Streamlit UI code separate from corpus-analysis logic.
- Add focused tests for analysis functions and keep expected values manually verifiable.
- Document preprocessing assumptions whenever tokenization or corpus definitions change.
- Keep corpus calculations deterministic and reproducible; never fabricate or approximate statistics.
- Run the test suite before finishing a change.
