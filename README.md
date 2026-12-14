# The New Economist

A personal daily briefing on economics, business and finance, published Monday to Saturday.

Read it at https://sanabria-claude-colab.github.io/new-economist/

## How it is built

- `data/YYMMDD.json`: one file per edition, the stories and their sources.
- `scripts/build_site.py`: checks every edition (story count, body length, regions, links, duplicates)
  and builds `editions/YYMMDD.html` and `index.html`. Run it from the repository root:
  `python3 scripts/build_site.py`. If a check fails it writes nothing and lists the problems.
- `assets/style.css`: the look of the site.

Every story is a summary written for this site; the full reporting belongs to the sources linked under each story.
