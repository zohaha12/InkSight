import requests
import os
import json
import textwrap

API_BASE_URL = "http://localhost:8000"
PREVIEW_DIR = os.path.join("evaluation", "chapter_previews")
os.makedirs(PREVIEW_DIR, exist_ok=True)

# These 5 chapters are the fixed test set for the ROUGE evaluation.
# Selected to cover 5 different books and 5 different topic areas.
# Chosen because they have proper named chapters (not just page ranges)
# and enough content (at least 2 pages) to summarise meaningfully.

CHOSEN_TEST_SET = [
    {
        "book_id": "producing_open_source_software",
        "chapter_number": 1,
        "chapter_title": "Introduction",
        "pages": "16-25",
        "why_chosen": "Named chapter, clear prose, 10 pages"
    },
    {
        "book_id": "producing_open_source_software",
        "chapter_number": 2,
        "chapter_title": "Getting Started",
        "pages": "26-51",
        "why_chosen": "Named chapter, 26 pages, practical software engineering content"
    },
    {
        "book_id": "computer_graphics_using_java_2d_and_3d_compress",
        "chapter_number": 1,
        "chapter_title": "Overview of Computer Graphics",
        "pages": "7-46",
        "why_chosen": "Named chapter, 40 pages, broad conceptual overview"
    },
    {
        "book_id": "computer_graphics_using_java_2d_and_3d_compress",
        "chapter_number": 2,
        "chapter_title": "2D Graphics: Basics",
        "pages": "47-84",
        "why_chosen": "Named chapter, 38 pages, different topic area to Ch1"
    },
    {
        "book_id": "algorithms_and_data_structures",
        "chapter_number": 2,
        "chapter_title": "Programming",
        "pages": "7-32",
        "why_chosen": "Named chapter, 26 pages, algorithms and data structures domain"
    },
]


def print_separator(char="─", width=65):
    print(char * width)


def fetch_chapter_pages(book_id: str, chapter_number: int) -> dict:
    """Fetch all pages for a chapter from the InkSight API."""
    url = f"{API_BASE_URL}/books/{book_id}/chapters/{chapter_number}/pages"
    try:
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        print("\n  Cannot connect to the InkSight API.")
        print("    Make sure your server is running:  uvicorn app:app --reload")
        return None
    except Exception as e:
        print(f"\n  API error: {e}")
        return None


def fetch_generated_summary(book_id: str, chapter_number: int) -> str:
    """Fetch InkSight's own AI summary for this chapter"""
    url = f"{API_BASE_URL}/summarize/chapter/{book_id}/{chapter_number}"
    try:
        r = requests.get(url, params={"level": "university"}, timeout=120)
        r.raise_for_status()
        data = r.json()
        return data.get("summary", "")
    except Exception:
        return "(Could not fetch AI summary — model may not be loaded yet)"


def display_chapter(entry: dict):
    book_id = entry["book_id"]
    ch_num  = entry["chapter_number"]
    ch_title = entry["chapter_title"]

    print_separator("═")
    print(f"  Book:    {book_id}")
    print(f"  Chapter: {ch_num} — {ch_title}  (pages {entry['pages']})")
    print_separator("═")

    print("\n Fetching chapter pages from API...")
    data = fetch_chapter_pages(book_id, ch_num)
    if not data:
        return

    pages = data.get("pages", [])
    total = data.get("total_in_chapter", 0)
    print(f"  Got {total} pages\n")

    # Build full text
    full_text_parts = []
    for page in pages:
        content = page.get("content", "").strip()
        page_num = page.get("number", "?")
        if content:
            full_text_parts.append(f"--- Page {page_num} ---\n{content}")

    full_text = "\n\n".join(full_text_parts)

    # Show first 3000 chars on screen 
    print_separator()
    print("CHAPTER TEXT PREVIEW (first 3000 characters):")
    print_separator()
    preview = full_text[:3000]
    for line in preview.split("\n"):
        print(textwrap.fill(line, width=80) if len(line) > 80 else line)
    if len(full_text) > 3000:
        print(f"\n... [{len(full_text) - 3000} more characters — see saved file]")

    # Save full text to file
    filename = f"{book_id}_ch{ch_num}.txt"
    filepath = os.path.join(PREVIEW_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"BOOK:    {book_id}\n")
        f.write(f"CHAPTER: {ch_num} — {ch_title}\n")
        f.write(f"PAGES:   {entry['pages']}\n")
        f.write("=" * 65 + "\n\n")
        f.write(full_text)

    print(f"\n Full text saved to: {filepath}")

    # Optionally fetch AI summary
    show_ai = input("\n Fetch InkSight's current AI summary too? (y/n): ").strip().lower()
    if show_ai == "y":
        print("   Fetching (may take 30–60 seconds if model is loading)...")
        ai_summary = fetch_generated_summary(book_id, ch_num)
        print_separator()
        print("AI-GENERATED SUMMARY:")
        print_separator()
        print(textwrap.fill(ai_summary, width=80))
        print()
    print()


def show_test_set_summary():
    """Print a clean table of the 5 test chapters."""
    print_separator("═")
    print("  INKSIGHT ROUGE EVALUATION —TEST SET")
    print_separator("═")
    print()
    for i, entry in enumerate(CHOSEN_TEST_SET, 1):
        print(f"  [{i}] Book:    {entry['book_id']}")
        print(f"      Chapter: {entry['chapter_number']} — {entry['chapter_title']}  (pp {entry['pages']})")
        print()
    print_separator()
    print()


def main():
    print("\n" + "═" * 65)
    print("  InkSight Chapter Content Fetcher")
    print("  Run this before writing reference summaries")
    print("═" * 65 + "\n")

    show_test_set_summary()

    while True:
        print("OPTIONS:")
        print("  Enter 1–5 to view that chapter")
        print("  Enter 'all' to fetch all 5 chapters at once")
        print("  Enter 'q' to quit")
        print()
        choice = input("Your choice: ").strip().lower()

        if choice == "q":
            print("\nDone. Open the .txt files in evaluation/chapter_previews/ to read them.")
            break
        elif choice == "all":
            for entry in CHOSEN_TEST_SET:
                display_chapter(entry)
        elif choice.isdigit() and 1 <= int(choice) <= 5:
            display_chapter(CHOSEN_TEST_SET[int(choice) - 1])
        else:
            print("  Invalid choice. Enter 1–5, 'all', or 'q'.\n")


if __name__ == "__main__":
    main()