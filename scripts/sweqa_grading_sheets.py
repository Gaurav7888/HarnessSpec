"""Split the private SWE-QA grading packet into one Excel sheet per grader, and back.

    # 1. Coordinator: split packet.json into blinded, balanced workbooks
    python scripts/sweqa_grading_sheets.py make \\
        --packet pilot/experiments/sweqa-ad-v2/reviewer/packet.json \\
        --out ~/sweqa-grading --graders Affan Dinesh Gaurav

    # 2. Each grader fills the yellow cells in their own workbook.

    # 3. Coordinator: validate every workbook and write the importer's JSON
    python scripts/sweqa_grading_sheets.py collect \\
        --packet pilot/experiments/sweqa-ad-v2/reviewer/packet.json \\
        --sheets ~/sweqa-grading/sweqa_grading_*.xlsx --out grades.json
    python pilot/run_sweqa.py --grade-only --resume --grades grades.json ...

The packet holds candidate and reference answers, so the workbooks and the grades
are private: keep them out of Git (pilot/experiments/ is already ignored).
``collect`` writes exactly the shape ``load_grades`` in pilot/run_sweqa.py accepts:
{grading_id: {correctness, completeness, relevance, clarity, reasoning, rationale}}.
Needs openpyxl (``pip install openpyxl``); the repository itself has no dependencies.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

RUBRIC = ("correctness", "completeness", "relevance", "clarity", "reasoning")
SPLIT_SEED = 20261129

FONT = "Arial"
HEAD_FILL = "1F3864"
INPUT_FILL = "FFF2CC"     # light yellow: cells the grader edits
REF_FILL = "F2F2F2"       # light grey: read-only reference material


def _openpyxl():
    try:
        import openpyxl  # noqa: F401
    except ImportError:  # pragma: no cover - message for the coordinator
        sys.exit("openpyxl is required: pip install openpyxl")
    return __import__("openpyxl")


def split(ids: list[str], graders: list[str], seed: int = SPLIT_SEED) -> dict[str, list[str]]:
    """Shuffle once with a fixed seed, then deal round-robin: sizes differ by at most one."""
    order = sorted(ids)
    random.Random(seed).shuffle(order)
    out = {name: [] for name in graders}
    for index, grading_id in enumerate(order):
        out[graders[index % len(graders)]].append(grading_id)
    return {name: sorted(chosen) for name, chosen in out.items()}


def _citations(entry: dict) -> str:
    return "\n".join(f"{c.get('file')}:{c.get('line')}" for c in entry.get("citations") or []) or "(none)"


def _evidence(entry: dict) -> str:
    ranges = entry.get("reference_ranges") or []
    if ranges:
        return "\n".join(f"{r.get('file')}:{r.get('start')}-{r.get('end')}" for r in ranges)
    return "\n".join(entry.get("reference_files") or []) or "(none)"


def make_workbook(entries: list[dict], grader: str, path: Path) -> None:
    openpyxl = _openpyxl()
    from openpyxl.comments import Comment
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = openpyxl.Workbook()
    thin = Side(style="thin", color="BFBFBF")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    # --- Instructions -------------------------------------------------------
    info = wb.active
    info.title = "Instructions"
    lines = [
        (f"SWE-QA answer grading: {grader}", True),
        (f"{len(entries)} answers, blinded: the condition that produced each answer is not shown.", False),
        ("", False),
        ("What to edit", True),
        ("Only the yellow cells on the Grades sheet: the five scores and the rationale. Grey cells are reference material.", False),
        ("Fill in your name, date and prior exposure in the yellow cells below.", False),
        ("", False),
        ("Rubric (from pilot/review/sweqa-ad-seed1-v1/REVIEW.md)", True),
        ("Give five independent whole-number scores from 0 to 10:", False),
        ("  correctness: factual accuracy;  completeness: coverage of the question;  relevance: focus on the question;", False),
        ("  clarity: intelligibility;  reasoning: soundness of the code-grounded explanation.", False),
        ("Check material claims against the reference answer and the source at the given repository and commit.", False),
        ("Write a short, nonempty rationale; cite path:line when an evidence error affects the score.", False),
        ("Total = 2 x sum of the five scores. 70+ passes, 50-69 is partial, below 50 fails. Only a pass counts as resolved.", False),
        ("The Total and Band columns are computed for you; the importer recomputes them and ignores these columns.", False),
        ("", False),
        ("Example row (format only; not a real answer)", True),
    ]
    for row, (text, bold) in enumerate(lines, start=1):
        cell = info.cell(row=row, column=1, value=text)
        cell.font = Font(name=FONT, bold=bold, size=14 if row == 1 else 11)
    example_row = len(lines) + 1
    headers = ["correctness", "completeness", "relevance", "clarity", "reasoning", "rationale", "Total", "Band"]
    for col, name in enumerate(headers, start=1):
        cell = info.cell(row=example_row, column=col, value=name)
        cell.font = Font(name=FONT, bold=True)
    sample = [8, 6, 9, 8, 7, "Correct mechanism; misses the fallback path in flask/app.py:812."]
    for col, value in enumerate(sample, start=1):
        cell = info.cell(row=example_row + 1, column=col, value=value)
        cell.font = Font(name=FONT, color="0000FF")
    total = info.cell(row=example_row + 1, column=7, value=f"=2*SUM(A{example_row + 1}:E{example_row + 1})")
    total.font = Font(name=FONT)
    band = info.cell(row=example_row + 1, column=8,
                     value=f'=IF(G{example_row + 1}>=70,"pass",IF(G{example_row + 1}>=50,"partial","fail"))')
    band.font = Font(name=FONT)

    prov = example_row + 3
    info.cell(row=prov, column=1, value="Provenance (returned to the coordinator with the grades)").font = Font(name=FONT, bold=True)
    for offset, label in enumerate(["Reviewer name or pseudonym", "Grading date",
                                    "Prior exposure to candidates, results or condition mapping (yes/no + detail)"], start=1):
        info.cell(row=prov + offset, column=1, value=label).font = Font(name=FONT)
        target = info.cell(row=prov + offset, column=2, value=grader if offset == 1 else None)
        target.fill = PatternFill("solid", fgColor=INPUT_FILL)
        target.font = Font(name=FONT, color="0000FF")
        target.border = box
    info.column_dimensions["A"].width = 60
    info.column_dimensions["B"].width = 40
    for col in "CDEFGH":
        info.column_dimensions[col].width = 14

    # --- Grades -------------------------------------------------------------
    sheet = wb.create_sheet("Grades")
    columns = [
        ("#", 5), ("grading_id", 18), ("Question", 45), ("Candidate answer", 70), ("Candidate citations", 26),
        ("Reference answer", 60), ("Reference evidence", 26), ("Repository @ commit", 24),
        ("correctness", 12), ("completeness", 13), ("relevance", 11), ("clarity", 10), ("reasoning", 11),
        ("Rationale", 50), ("Total", 8), ("Band", 9),
    ]
    for col, (name, width) in enumerate(columns, start=1):
        cell = sheet.cell(row=1, column=col, value=name)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=HEAD_FILL)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        cell.border = box
        sheet.column_dimensions[cell.column_letter].width = width
    sheet.freeze_panes = "C2"
    sheet["I1"].comment = Comment("Score columns I-M: whole numbers 0-10. Rubric on the Instructions sheet.", "harnessspec")

    scores = DataValidation(type="whole", operator="between", formula1="0", formula2="10", allow_blank=True,
                            showErrorMessage=True, errorTitle="Score out of range",
                            error="Enter a whole number from 0 to 10.")
    sheet.add_data_validation(scores)

    for index, entry in enumerate(entries, start=2):
        values = [
            index - 1, entry["grading_id"], entry.get("question", ""), entry.get("candidate_answer", ""),
            _citations(entry), entry.get("reference_answer", ""), _evidence(entry),
            f"{entry.get('repo', '')} @ {str(entry.get('revision', ''))[:12]}",
        ]
        for col, value in enumerate(values, start=1):
            cell = sheet.cell(row=index, column=col, value=value)
            cell.font = Font(name=FONT, size=10)
            cell.alignment = wrap
            cell.fill = PatternFill("solid", fgColor=REF_FILL)
            cell.border = box
        for col in range(9, 15):  # I..N: five scores and rationale
            cell = sheet.cell(row=index, column=col)
            cell.fill = PatternFill("solid", fgColor=INPUT_FILL)
            cell.font = Font(name=FONT, size=10, color="0000FF")
            cell.alignment = wrap
            cell.border = box
        scores.add(f"I{index}:M{index}")
        total_cell = sheet.cell(row=index, column=15, value=f'=IF(COUNT(I{index}:M{index})=5,2*SUM(I{index}:M{index}),"")')
        band_cell = sheet.cell(row=index, column=16,
                               value=f'=IF(O{index}="","",IF(O{index}>=70,"pass",IF(O{index}>=50,"partial","fail")))')
        for cell in (total_cell, band_cell):
            cell.font = Font(name=FONT, size=10)
            cell.alignment = Alignment(horizontal="center", vertical="top")
            cell.border = box
        sheet.row_dimensions[index].height = 150

    last = len(entries) + 1
    summary = last + 2
    labels = [("Answers", f"=COUNTA(B2:B{last})"),
              ("Fully scored", f'=SUMPRODUCT(--(O2:O{last}<>""))'),
              ("Rationale written", f'=SUMPRODUCT(--(LEN(TRIM(N2:N{last}))>0))'),
              ("Pass", f'=COUNTIF(P2:P{last},"pass")'),
              ("Partial", f'=COUNTIF(P2:P{last},"partial")'),
              ("Fail", f'=COUNTIF(P2:P{last},"fail")')]
    for offset, (label, formula) in enumerate(labels):
        sheet.cell(row=summary + offset, column=2, value=label).font = Font(name=FONT, bold=True)
        sheet.cell(row=summary + offset, column=3, value=formula).font = Font(name=FONT)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def make(packet_path: Path, out: Path, graders: list[str], seed: int) -> dict[str, list[str]]:
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    by_id = {entry["grading_id"]: entry for entry in packet}
    if len(by_id) != len(packet):
        sys.exit("packet has duplicate grading_id values")
    assignment = split(list(by_id), graders, seed)
    for grader, ids in assignment.items():
        make_workbook([by_id[i] for i in ids], grader, out / f"sweqa_grading_{grader}.xlsx")
    (out / "assignment.json").write_text(json.dumps(
        {"seed": seed, "packet": str(packet_path), "assignment": assignment}, indent=2) + "\n", encoding="utf-8")
    return assignment


def read_grades(path: Path) -> tuple[dict[str, dict], list[str]]:
    """Grades from one workbook, plus a list of problems (empty when complete)."""
    openpyxl = _openpyxl()
    sheet = openpyxl.load_workbook(path, data_only=False)["Grades"]
    header = [cell.value for cell in sheet[1]]
    col = {name: header.index(name) for name in ("grading_id", *RUBRIC, "Rationale")}
    grades, problems = {}, []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        grading_id = row[col["grading_id"]]
        if not grading_id or not isinstance(grading_id, str) or row[0] in (None, "") or not isinstance(row[0], int):
            continue
        grade = {}
        for name in RUBRIC:
            value = row[col[name]]
            if isinstance(value, float) and value.is_integer():
                value = int(value)
            if type(value) is not int or not 0 <= value <= 10:
                problems.append(f"{path.name} {grading_id}: {name} must be a whole number 0-10 (got {value!r})")
            grade[name] = value
        rationale = row[col["Rationale"]]
        if not isinstance(rationale, str) or not rationale.strip():
            problems.append(f"{path.name} {grading_id}: rationale is empty")
        grade["rationale"] = rationale.strip() if isinstance(rationale, str) else rationale
        grades[grading_id] = grade
    return grades, problems


def collect(packet_path: Path, sheets: list[Path], out: Path) -> dict:
    expected = {entry["grading_id"] for entry in json.loads(packet_path.read_text(encoding="utf-8"))}
    merged, problems = {}, []
    for path in sheets:
        grades, found = read_grades(path)
        problems += found
        for grading_id in grades.keys() & merged.keys():
            problems.append(f"{grading_id} is graded in more than one workbook")
        merged.update(grades)
    missing, unknown = expected - merged.keys(), merged.keys() - expected
    problems += [f"{i}: not graded in any workbook" for i in sorted(missing)]
    problems += [f"{i}: not in the packet" for i in sorted(unknown)]
    if problems:
        sys.exit("grades are incomplete:\n  " + "\n  ".join(problems))
    out.write_text(json.dumps({k: merged[k] for k in sorted(merged)}, indent=2) + "\n", encoding="utf-8")
    return merged


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    m = sub.add_parser("make", help="split the packet into one workbook per grader")
    m.add_argument("--packet", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--graders", nargs="+", required=True)
    m.add_argument("--seed", type=int, default=SPLIT_SEED)
    c = sub.add_parser("collect", help="validate filled workbooks and write the importer's JSON")
    c.add_argument("--packet", type=Path, required=True)
    c.add_argument("--sheets", type=Path, nargs="+", required=True)
    c.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "make":
        for grader, ids in make(args.packet, args.out, args.graders, args.seed).items():
            print(f"{grader}: {len(ids)} answers -> {args.out / f'sweqa_grading_{grader}.xlsx'}")
    else:
        merged = collect(args.packet, args.sheets, args.out)
        print(f"{len(merged)} grades -> {args.out}")


if __name__ == "__main__":
    main()
