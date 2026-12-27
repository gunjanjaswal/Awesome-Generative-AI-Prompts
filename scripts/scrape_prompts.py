#!/usr/bin/env python3
"""
Daily prompt update.

Pulls new prompts from the public-domain (CC0) prompts.csv in
f/awesome-chatgpt-prompts, adds the ones this collection doesn't have yet to
prompts.json, and refreshes the stats table and the "Latest Community Prompts"
section of README.md. Nothing is written when there is nothing new, so the
workflow only commits on days that actually bring new prompts.
"""

import csv
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).parent.parent
PROMPTS_FILE = ROOT / "prompts.json"
README_FILE = ROOT / "README.md"

SOURCE_CSV = "https://raw.githubusercontent.com/f/awesome-chatgpt-prompts/main/prompts.csv"
SOURCE_REPO = "https://github.com/f/awesome-chatgpt-prompts"
MAX_NEW_PER_RUN = 10
LATEST_IN_README = 15

CATEGORY_LABELS = {
    "coding": "💻 Coding & Development",
    "content-creation": "✍️ Content Creation",
    "business": "💼 Business & Professional",
    "learning": "📚 Learning & Education",
    "creative": "🎨 Creative & Storytelling",
    "productivity": "⚡ Productivity & Planning",
    "image-generation": "🖼️ Image Generation",
    "general": "🧩 General",
}


def categorize_prompt(text: str) -> str:
    """Pick a category from keywords in the prompt."""
    t = text.lower()
    if any(w in t for w in ["code", "function", "debug", "programming", "developer"]):
        return "coding"
    if any(w in t for w in ["write", "blog", "article", "content", "copy"]):
        return "content-creation"
    if any(w in t for w in ["business", "swot", "strategy", "marketing", "email"]):
        return "business"
    if any(w in t for w in ["learn", "explain", "teach", "study", "education"]):
        return "learning"
    if any(w in t for w in ["story", "creative", "character", "narrative"]):
        return "creative"
    if any(w in t for w in ["schedule", "plan", "organize", "productivity"]):
        return "productivity"
    if any(w in t for w in ["image", "photo", "picture", "dall-e", "midjourney"]):
        return "image-generation"
    return "general"


def assess_difficulty(text: str) -> str:
    if len(text) > 1200:
        return "advanced"
    if len(text) > 400:
        return "intermediate"
    return "beginner"


def fetch_source_rows() -> list:
    response = requests.get(SOURCE_CSV, timeout=60)
    response.raise_for_status()
    csv.field_size_limit(10**8)
    return list(csv.DictReader(io.StringIO(response.text)))


def usable(row: dict) -> bool:
    text = (row.get("prompt") or "").strip()
    if (row.get("type") or "TEXT").upper() != "TEXT":
        return False
    if not 80 <= len(text) <= 4000:
        return False
    # skip prompts that are really links to someone's product or data feed
    if re.search(r"https?://", text):
        return False
    return bool((row.get("act") or "").strip())


def pick_new_rows(data: dict, rows: list) -> tuple:
    """Rows added to the source since the last run, oldest first.

    `source_watermark` remembers the last source row this collection has
    looked at (by title, with its index as a fallback if the title moves).
    The first run has no watermark and seeds with the newest prompts; after
    that only rows below the watermark are new. A busy day upstream is spread
    over several runs rather than skipped.
    """
    mark = data.get("source_watermark")
    if mark is None:
        candidates = [r for r in reversed(rows) if usable(r)][:MAX_NEW_PER_RUN]
        return list(reversed(candidates)), len(rows) - 1
    titles = [r["act"].strip() for r in rows]
    start = titles.index(mark["title"]) + 1 if mark["title"] in titles else mark["index"] + 1
    picked, last = [], start - 1
    for i in range(start, len(rows)):
        last = i
        if usable(rows[i]):
            picked.append(rows[i])
            if len(picked) == MAX_NEW_PER_RUN:
                break
    return picked, last


def add_new_prompts(data: dict, rows: list, today: str) -> int:
    prompts = data["prompts"]
    have_titles = {p.get("source_title") for p in prompts if p.get("source_title")}
    have_texts = {p["prompt"].strip() for p in prompts}

    new_rows, last = pick_new_rows(data, rows)
    if rows and last >= 0:
        data["source_watermark"] = {"title": rows[last]["act"].strip(), "index": last}
    picked = []
    for row in new_rows:
        title, text = row["act"].strip(), row["prompt"].strip()
        if title in have_titles or text in have_texts:
            continue
        picked.append(row)
        have_titles.add(title)
        have_texts.add(text)

    next_n = sum(1 for p in prompts if p["id"].startswith("community-")) + 1
    for row in picked:
        text = row["prompt"].strip()
        for_devs = (row.get("for_devs") or "").strip().upper() == "TRUE"
        category = "coding" if for_devs else categorize_prompt(text)
        contributor = (row.get("contributor") or "").strip()
        prompts.append({
            "id": f"community-{next_n:04d}",
            "title": row["act"].strip(),
            "prompt": text,
            "description": "Community prompt from awesome-chatgpt-prompts (CC0)",
            "category": category,
            "difficulty": assess_difficulty(text),
            "models": ["chatgpt", "claude", "gemini"],
            "tags": [],
            "contributor": contributor,
            "source": SOURCE_REPO,
            "source_title": row["act"].strip(),
            "date_added": today,
        })
        data.setdefault("categories", {}).setdefault(category, CATEGORY_LABELS.get(category, category))
        next_n += 1
    return len(picked)


def replace_between(text: str, start: str, end: str, body: str) -> str:
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        raise SystemExit(f"README is missing the {start} marker")
    return pattern.sub(lambda _: f"{start}\n{body}\n{end}", text, count=1)


def fence_for(text: str) -> str:
    return "~~~~" if "```" in text else "```"


def render_readme(data: dict) -> None:
    readme = README_FILE.read_text(encoding="utf-8")
    prompts = data["prompts"]
    rated = [p["rating"] for p in prompts if isinstance(p.get("rating"), (int, float))]
    updated = datetime.strptime(data["last_updated"], "%Y-%m-%d").strftime("%b %d, %Y")
    stats = (
        "| 📝 Total Prompts | 🗂️ Categories | ⭐ Curated Avg Rating | 🔄 Last Updated |\n"
        "|:---:|:---:|:---:|:---:|\n"
        f"| **{len(prompts)}** | **{len({p['category'] for p in prompts})}** | "
        f"**{sum(rated) / len(rated):.1f}/5.0** | **{updated}** |"
    )
    readme = replace_between(readme, "<!-- STATS:START -->", "<!-- STATS:END -->", stats)

    community = [p for p in prompts if p["id"].startswith("community-")]
    latest = sorted(community, key=lambda p: (p["date_added"], p["id"]), reverse=True)[:LATEST_IN_README]
    blocks = []
    for p in latest:
        by = f" | **By:** [@{p['contributor']}](https://github.com/{p['contributor']})" if p.get("contributor") else ""
        fence = fence_for(p["prompt"])
        blocks.append(
            f"### {p['title']}\n"
            f"**Category:** {CATEGORY_LABELS.get(p['category'], p['category'])} | "
            f"**Added:** {p['date_added']}{by}\n\n"
            "<details>\n<summary><b>📋 Click to view prompt</b></summary>\n\n"
            f"{fence}\n{p['prompt']}\n{fence}\n\n</details>\n"
        )
    body = "\n".join(blocks) if blocks else "_New prompts will appear here after the next daily update._"
    readme = replace_between(readme, "<!-- LATEST:START -->", "<!-- LATEST:END -->", body)
    README_FILE.write_text(readme, encoding="utf-8")


def main() -> None:
    data = json.loads(PROMPTS_FILE.read_text(encoding="utf-8"))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    before = json.dumps(data, sort_keys=True)
    added = add_new_prompts(data, fetch_source_rows(), today)
    if added:
        data["total_prompts"] = len(data["prompts"])
        data["last_updated"] = today
    if json.dumps(data, sort_keys=True) != before:
        PROMPTS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    render_readme(data)
    print(f"New prompts added: {added}. Total: {len(data['prompts'])}.")


if __name__ == "__main__":
    main()
