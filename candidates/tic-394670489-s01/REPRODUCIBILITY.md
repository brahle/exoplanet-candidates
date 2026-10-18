# Evidence inspection

Run `uv sync --frozen && uv run python scripts/catalogue.py check` and `uv run python -m unittest discover -s tests`. These validate structured values, bookkeeping and artifact hashes. They do not repeat LEO or establish scientific validity. Exact raw FITS, pixel cutouts and prepared arrays remain external; source-product identifiers and hashes are retained. Scientific JSON is a derived public projection with private storage locations removed. Figures are unchanged copies. The release manifest records the public source commit.
