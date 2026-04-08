import json
import os
import sys
import datetime
import requests
from rouge_score import rouge_scorer

# ── Configuration ──────────────────────────────────────────────────────────────
API_BASE_URL      = "http://localhost:8000"
REFERENCES_FILE   = os.path.join("evaluation", "reference_summaries.json")
RESULTS_DIR       = os.path.join("evaluation", "results")
ACADEMIC_LEVEL    = "university"
SUCCESS_THRESHOLD = 0.45   # ROUGE-L F1 threshold from dissertation
# ───────────────────────────────────────────────────────────────────────────────

os.makedirs(RESULTS_DIR, exist_ok=True)


def print_separator(char="─", width=68):
    print(char * width)


def load_references(path: str):
    """Load and validate reference summaries file."""
    if not os.path.exists(path):
        print(f"  File not found: {path}")
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        refs = json.load(f)

    # Check that all references have been filled in
    unfilled = []
    for r in refs:
        if r["reference_summary"].startswith("REPLACE THIS"):
            unfilled.append(f"  • {r['id']} — {r['chapter_title']}")

    if unfilled:
        print("\n The following reference summaries have NOT been written yet:")
        for u in unfilled:
            print(u)
        print("  Run evaluation/fetch_chapter_content.py to read the chapter text first.\n")
        ans = input("  Continue anyway with the remaining filled entries? (y/n): ").strip().lower()
        if ans != "y":
            sys.exit(0)
        # Filter to only filled ones
        refs = [r for r in refs if not r["reference_summary"].startswith("REPLACE THIS")]

    return refs


def check_api_connection():
    """Check that the FastAPI server is reachable before we start."""
    try:
        r = requests.get(f"{API_BASE_URL}/health", timeout=10)
        r.raise_for_status()
        data = r.json()
        print(f"  API connected  |  Books loaded: {data.get('books', '?')}")
        return True
    except requests.exceptions.ConnectionError:
        print("  Cannot connect to InkSight API.")
        return False
    except Exception as e:
        print(f"  API health check failed: {e}")
        return False


def get_generated_summary(book_id: str, chapter_number: int) -> tuple[str, str]:
    url = f"{API_BASE_URL}/summarize/chapter/{book_id}/{chapter_number}"
    params = {"level": ACADEMIC_LEVEL}

    try:
        print(f"   Calling API: GET /summarize/chapter/{book_id}/{chapter_number}")
        response = requests.get(url, params=params, timeout=180)  # 3 min — model may be loading
        response.raise_for_status()
        data = response.json()
        summary = data.get("summary", "").strip()

        if not summary:
            return "", "API returned empty summary"

        return summary, ""

    except requests.exceptions.Timeout:
        return "", "API timed out (180s) — model may still be loading, try again"
    except requests.exceptions.HTTPError as e:
        return "", f"HTTP {e.response.status_code}: {e.response.text[:200]}"
    except Exception as e:
        return "", str(e)


def compute_rouge(hypothesis: str, reference: str) -> dict:
    """
    Compute ROUGE-1, ROUGE-2, ROUGE-L scores.

    hypothesis = generated summary 
    reference  = human-written reference summary
    """
    scorer = rouge_scorer.RougeScorer(
        ["rouge1", "rouge2", "rougeL"],
        use_stemmer=True   # Stemming improves scores for academic text
    )
    scores = scorer.score(reference, hypothesis)

    return {
        "rouge1": {
            "precision": round(scores["rouge1"].precision, 4),
            "recall":    round(scores["rouge1"].recall,    4),
            "f1":        round(scores["rouge1"].fmeasure,  4),
        },
        "rouge2": {
            "precision": round(scores["rouge2"].precision, 4),
            "recall":    round(scores["rouge2"].recall,    4),
            "f1":        round(scores["rouge2"].fmeasure,  4),
        },
        "rougeL": {
            "precision": round(scores["rougeL"].precision, 4),
            "recall":    round(scores["rougeL"].recall,    4),
            "f1":        round(scores["rougeL"].fmeasure,  4),
        },
    }


def format_score_row(label: str, scores: dict) -> str:
    """Format a single scores row for the display table."""
    r1 = scores["rouge1"]["f1"]
    r2 = scores["rouge2"]["f1"]
    rl = scores["rougeL"]["f1"]
    status = "PASS" if rl >= SUCCESS_THRESHOLD else "FAIL"
    return f"  {label:<42} {r1:.4f}   {r2:.4f}   {rl:.4f}   {status}"


def run_evaluation():
    print("\n" + "═" * 68)
    print("  InkSight ROUGE Evaluation")
    print("  Dissertation AI Accuracy Assessment")
    print("═" * 68)

    # ── 1. Check API ──────────────────────────────────────────────────────────
    print("\n  Checking API connection...")
    if not check_api_connection():
        sys.exit(1)

    # ── 2. Load references ────────────────────────────────────────────────────
    print(f"\n Loading reference summaries from: {REFERENCES_FILE}")
    references = load_references(REFERENCES_FILE)
    print(f"    Found {len(references)} reference(s) ready for evaluation\n")

    # ── 3. Main evaluation loop ───────────────────────────────────────────────
    all_results   = []
    rouge_l_scores = []
    skipped        = []

    for i, ref in enumerate(references, 1):
        book_id    = ref["book_id"]
        ch_num     = ref["chapter_number"]
        ch_title   = ref.get("chapter_title", f"Chapter {ch_num}")
        ref_id     = ref["id"]

        print_separator()
        print(f"  [{i}/{len(references)}]  {ch_title}")
        print(f"  Book: {book_id}   Chapter: {ch_num}")
        print_separator()

        # Get generated summary
        generated, error = get_generated_summary(book_id, ch_num)

        if error or len(generated) < 20:
            msg = error or "Summary too short"
            print(f"    Skipped: {msg}")
            skipped.append({"id": ref_id, "reason": msg})
            print()
            continue

        ref_text = ref["reference_summary"]

        print(f" Reference  ({len(ref_text)} chars): {ref_text[:120]}...")
        print(f" Generated ({len(generated)} chars): {generated[:120]}...")

        # Compute scores
        scores    = compute_rouge(generated, ref_text)
        rouge_l   = scores["rougeL"]["f1"]
        rouge_l_scores.append(rouge_l)

        passed = rouge_l >= SUCCESS_THRESHOLD
        status = " PASS" if passed else " FAIL"

        print(f"\n  ROUGE-1 F1: {scores['rouge1']['f1']:.4f}")
        print(f"   ROUGE-2 F1: {scores['rouge2']['f1']:.4f}")
        print(f"   ROUGE-L F1: {rouge_l:.4f}   {status}\n")

        all_results.append({
            "id":                 ref_id,
            "book_id":            book_id,
            "chapter_number":     ch_num,
            "chapter_title":      ch_title,
            "reference_summary":  ref_text,
            "generated_summary":  generated,
            "scores":             scores,
            "rouge_l_f1":         rouge_l,
            "passed":             passed,
        })

    # ── 4. Aggregate results ──────────────────────────────────────────────────
    print_separator("═")
    print("  FINAL RESULTS SUMMARY")
    print_separator("═")

    if not rouge_l_scores:
        print("\n  No chapters were successfully evaluated.")
        print("     Check that your API is running and reference_summaries.json is filled in.")
        return None

    avg_rouge1  = sum(r["scores"]["rouge1"]["f1"] for r in all_results) / len(all_results)
    avg_rouge2  = sum(r["scores"]["rouge2"]["f1"] for r in all_results) / len(all_results)
    avg_rouge_l = sum(rouge_l_scores) / len(rouge_l_scores)
    passed_count = sum(1 for s in rouge_l_scores if s >= SUCCESS_THRESHOLD)
    overall_pass = avg_rouge_l >= SUCCESS_THRESHOLD

    # Results table 
    print()
    print(f"  {'Chapter':<42} {'R-1':>6}   {'R-2':>6}   {'R-L':>6}   {'Result'}")
    print_separator()
    for r in all_results:
        label = f"{r['chapter_title'][:40]}"
        print(format_score_row(label, r["scores"]))
    if skipped:
        for s in skipped:
            print(f"  {'[SKIPPED] ' + s['id']:<42} {'—':>6}   {'—':>6}   {'—':>6}    skip")
    print_separator()
    print(f"  {'AVERAGE':<42} {avg_rouge1:.4f}   {avg_rouge2:.4f}   {avg_rouge_l:.4f}   {' PASS' if overall_pass else ' FAIL'}")
    print_separator()
    print()
    print(f"  Chapters evaluated:   {len(rouge_l_scores)}")
    print(f"  Chapters skipped:     {len(skipped)}")
    print(f"  Chapters passing:     {passed_count} / {len(rouge_l_scores)}")
    print(f"  Success criterion:    ROUGE-L F1 >= {SUCCESS_THRESHOLD}")
    print(f"  Average ROUGE-L F1:   {avg_rouge_l:.4f}")
    print(f"  Overall result:       {' CRITERION MET' if overall_pass else ' CRITERION NOT MET'}")
    print()

    # ── 5. Save full results JSON ─────────────────────────────────────────────
    timestamp   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(RESULTS_DIR, f"rouge_results_{timestamp}.json")

    final_output = {
        "evaluation_metadata": {
            "date":               datetime.datetime.now().isoformat(),
            "model":              "google/flan-t5-base",
            "academic_level":     ACADEMIC_LEVEL,
            "success_criterion":  f"ROUGE-L F1 >= {SUCCESS_THRESHOLD}",
            "use_stemmer":        True,
            "api_base_url":       API_BASE_URL,
        },
        "aggregate_results": {
            "chapters_evaluated":  len(rouge_l_scores),
            "chapters_skipped":    len(skipped),
            "chapters_passing":    passed_count,
            "average_rouge1_f1":  round(avg_rouge1, 4),
            "average_rouge2_f1":  round(avg_rouge2, 4),
            "average_rouge_l_f1": round(avg_rouge_l, 4),
            "criterion_met":       overall_pass,
        },
        "per_chapter_results": all_results,
        "skipped":             skipped,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(final_output, f, indent=2, ensure_ascii=False)

    print(f"  Full results saved to: {output_path}")
    print()
    print_separator("═")

    return final_output


if __name__ == "__main__":
    run_evaluation()