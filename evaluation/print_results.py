import json
import os
import sys
import glob

RESULTS_DIR       = os.path.join("evaluation", "results")
SUCCESS_THRESHOLD = 0.45


def print_separator(char="─", width=68):
    print(char * width)


def load_results_file(filepath: str) -> dict:
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def display_results(data: dict):
    meta = data.get("evaluation_metadata", {})
    agg  = data.get("aggregate_results",  {})
    per  = data.get("per_chapter_results", [])
    skip = data.get("skipped", [])

    print("\n" + "═" * 68)
    print("  InkSight ROUGE Evaluation — Saved Results")
    print("═" * 68)
    print(f"\n  Date:           {meta.get('date', 'unknown')}")
    print(f"  Model:          {meta.get('model', 'unknown')}")
    print(f"  Academic level: {meta.get('academic_level', 'unknown')}")
    print(f"  Criterion:      {meta.get('success_criterion', 'ROUGE-L F1 >= 0.45')}")
    print()

    # Per-chapter table
    print(f"  {'Chapter':<42} {'R-1':>6}   {'R-2':>6}   {'R-L':>6}   Result")
    print_separator()
    for r in per:
        label  = r.get("chapter_title", r.get("id", "?"))[:40]
        r1     = r["scores"]["rouge1"]["f1"]
        r2     = r["scores"]["rouge2"]["f1"]
        rl     = r["scores"]["rougeL"]["f1"]
        status = " PASS" if r["passed"] else " FAIL"
        print(f"  {label:<42} {r1:.4f}   {r2:.4f}   {rl:.4f}   {status}")

    for s in skip:
        print(f"  {'[SKIPPED] ' + s['id']:<42} {'—':>6}   {'—':>6}   {'—':>6}    skip")

    print_separator()
    r1_avg = agg.get("average_rouge1_f1", 0)
    r2_avg = agg.get("average_rouge2_f1", 0)
    rl_avg = agg.get("average_rouge_l_f1", 0)
    passed = agg.get("criterion_met", False)
    print(f"  {'AVERAGE':<42} {r1_avg:.4f}   {r2_avg:.4f}   {rl_avg:.4f}   {' PASS' if passed else ' FAIL'}")
    print_separator()
    print()
    print(f"  Chapters evaluated: {agg.get('chapters_evaluated', '?')}")
    print(f"  Chapters passing:   {agg.get('chapters_passing', '?')} / {agg.get('chapters_evaluated', '?')}")
    print(f"  Average ROUGE-L:    {rl_avg:.4f}")
    print(f"  Criterion met:      {'YES' if passed else 'NO'}")
    print()

    # Show generated vs reference side-by-side for each chapter
    show_text = input("  Show generated vs reference text for each chapter? (y/n): ").strip().lower()
    if show_text == "y":
        for r in per:
            print()
            print_separator("═")
            print(f"  Chapter: {r.get('chapter_title', r['id'])}")
            print_separator("═")
            print("  REFERENCE (human-written):")
            print(f"    {r['reference_summary']}")
            print()
            print("  GENERATED (InkSight AI):")
            print(f"    {r['generated_summary']}")
            print()
            print(f"  ROUGE-L F1: {r['rouge_l_f1']:.4f}  {'Pass' if r['passed'] else 'Fail'}")

    print_separator("═")


def main():
    # Check if a filename was passed as argument
    if len(sys.argv) > 1:
        filename = sys.argv[1]
        if not filename.startswith(RESULTS_DIR):
            filepath = os.path.join(RESULTS_DIR, filename)
        else:
            filepath = filename

        if not os.path.exists(filepath):
            print(f" File not found: {filepath}")
            sys.exit(1)
    else:
        # Find all results files and pick the most recent
        pattern = os.path.join(RESULTS_DIR, "rouge_results_*.json")
        files   = sorted(glob.glob(pattern))

        if not files:
            print(f"\n No results files found in {RESULTS_DIR}/")
            print("    Run  python evaluation/rouge_eval.py  first.\n")
            sys.exit(1)

        if len(files) == 1:
            filepath = files[0]
            print(f"\n  Loading: {filepath}")
        else:
            print(f"\n  Found {len(files)} results files:")
            for i, f in enumerate(files, 1):
                print(f"    [{i}] {os.path.basename(f)}")
            print(f"    [Enter] Load most recent: {os.path.basename(files[-1])}")
            choice = input("\n  Choose file (number or Enter): ").strip()
            if choice == "":
                filepath = files[-1]
            elif choice.isdigit() and 1 <= int(choice) <= len(files):
                filepath = files[int(choice) - 1]
            else:
                print("  Invalid choice.")
                sys.exit(1)

    data = load_results_file(filepath)
    display_results(data)


if __name__ == "__main__":
    main()