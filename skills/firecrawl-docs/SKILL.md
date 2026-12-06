---
name: firecrawl-docs
description: Map a public documentation site or crawl a scoped section into a local collection of markdown files for research or offline reference.
---

Use the configured firecrawl-local MCP map tool to discover candidate URLs. Check the path, language and version against the user's scope. A map lists addresses. Scrape selected pages if only a few are relevant. For a connected section, start a crawl at the section root with a page limit appropriate to the request.

For a local collection, point the CLI at a fresh output directory. For example, to collect up to twelve pages under the projects section of the uv documentation, run the following command.

```sh
firecrawl-local crawl 'https://docs.astral.sh/uv/concepts/projects/' --public-only --limit 12 --out ./uv-project-docs
```

Use path filters when the section has adjacent translations or versions. For MCP crawls, poll the returned job ID until it reaches a terminal state. Inspect the file count and sample the markdown for actual article text. Report the starting URL, pages collected, output location and any gaps or limits that affect coverage.
