# Automated Daily Updates

This repository pulls in new prompts on its own every day.

## How it works

1. **Daily run.** A GitHub Action runs at 00:00 UTC (you can also start it by hand from the Actions tab: "Daily Prompt Updates", then "Run workflow").
2. **Source.** It reads `prompts.csv` from [awesome-chatgpt-prompts](https://github.com/f/awesome-chatgpt-prompts), a large community collection that gets new prompts every week. Its prompt data is dedicated to the public domain under CC0, so it can be reused freely. Each imported prompt keeps a link back to the source and credits its contributor.
3. **Filtering.** Only text prompts between 80 and 4,000 characters are taken, prompts that are really links to a product or data feed are skipped, and anything already in this collection is ignored. At most 10 new prompts are added per run, newest first.
4. **Categories.** Prompts the source marks as developer prompts go under Coding. The rest are sorted by keywords into the existing categories, with a General bucket for anything that fits none of them.
5. **Output.** New prompts are appended to [`prompts.json`](../prompts.json). The stats table and the "Latest Community Prompts" section of the README are rebuilt from it, showing the newest 15.
6. **Commit.** The workflow commits only when something actually changed, so quiet days leave no empty commits. A keepalive step stops GitHub from switching the schedule off if the repo goes 50 days without a commit.

## Files

- Workflow: [`.github/workflows/daily-update.yml`](../.github/workflows/daily-update.yml)
- Update script: [`scripts/scrape_prompts.py`](../scripts/scrape_prompts.py)

To run it locally:

```bash
pip install requests
python scripts/scrape_prompts.py
```

## Hand-picked prompts and submissions

The curated prompts at the top of the README are reviewed by hand and aren't touched by the daily job. Submissions are welcome through the [Submit Prompt issue form](https://github.com/gunjanjaswal/Awesome-Generative-AI-Prompts/issues/new?template=submit-prompt.yml) or a pull request to `prompts.json`.

## Checking on it

The [Actions tab](https://github.com/gunjanjaswal/Awesome-Generative-AI-Prompts/actions) shows each daily run and how many prompts it added.
