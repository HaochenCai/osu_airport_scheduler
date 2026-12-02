"""Build the OSU Airport data survey (Word + Excel) for staff interviews."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn, nsmap
from docx.shared import Inches, Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation


SCARLET = RGBColor(0xBB, 0x00, 0x00)
DARK = RGBColor(0x22, 0x22, 0x22)
GRAY = RGBColor(0x55, 0x55, 0x55)
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"

XL_HEADER = PatternFill("solid", fgColor="BB0000")
XL_HEADER_FONT = Font(color="FFFFFF", bold=True)
XL_REQ = PatternFill("solid", fgColor="F4CCCC")
XL_OPT = PatternFill("solid", fgColor="FFF2CC")
XL_NOTE = PatternFill("solid", fgColor="D9E2F3")
XL_TITLE = Font(bold=True, size=16, color="BB0000")
THIN = Border(
    left=Side(style="thin", color="B0B0B0"),
    right=Side(style="thin", color="B0B0B0"),
    top=Side(style="thin", color="B0B0B0"),
    bottom=Side(style="thin", color="B0B0B0"),
)


def _set_run(run, *, size=11, bold=False, color=DARK, italic=False):
    run.font.name = "Calibri"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color


def _p(doc, text="", *, size=11, bold=False, color=DARK, italic=False, space_after=6, center=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(0)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if text:
        _set_run(p.add_run(text), size=size, bold=bold, color=color, italic=italic)
    return p


def _add_heading_bar(doc, text):
    p = _p(doc, text, size=14, bold=True, color=SCARLET, space_after=8)
    return p


def _shade_header(cell, hex_color="BB0000"):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    shd.set(qn("w:val"), "clear")
    tcPr.append(shd)
    for p in cell.paragraphs:
        for run in p.runs:
            run.font.color.rgb = RGBColor(255, 255, 255)
            run.font.bold = True


def _set_cell(cell, text, *, bold=False, size=10):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(text)
    _set_run(run, size=size, bold=bold)
    cell.vertical_alignment = 1


def _add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        _set_cell(table.rows[0].cells[i], h, bold=True, size=10)
        _shade_header(table.rows[0].cells[i])
    for r, row in enumerate(rows, start=1):
        for c, value in enumerate(row):
            _set_cell(table.rows[r].cells[c], value, size=10)
    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph()
    return table


def _blank_line(label="Answer"):
    return f"{label}: ________________________________________________"


def write_word(path: Path) -> Path:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)

    _p(doc, "THE OHIO STATE UNIVERSITY", size=11, bold=True, color=SCARLET, center=True, space_after=0)
    _p(doc, "Department of Integrated Systems Engineering  ·  ISE 4900  ·  Group 8", size=10, color=GRAY, center=True, space_after=12)
    _p(doc, "OSU Airport Operations Data Survey", size=22, bold=True, color=DARK, center=True, space_after=4)
    _p(
        doc,
        "Aircraft  ·  Instructors  ·  Simulators  ·  Schedule  ·  Weather  ·  Maintenance",
        size=11,
        italic=True,
        color=GRAY,
        center=True,
        space_after=12,
    )

    _add_table(
        doc,
        ["Field", "Please fill in"],
        [
            ["Meeting date", ""],
            ["Airport / unit", "The Ohio State University Airport (KOSU)"],
            ["Staff present (name, role)", ""],
            ["Group 8 contact", "Dawson Doren, Jackson Stahl, Daniel Park, Haochen Cai"],
            ["Best follow-up email / phone", ""],
        ],
        [2.2, 4.6],
    )

    _add_heading_bar(doc, "1. Why we are asking")
    _p(
        doc,
        "We are building a week-ahead operations model for the airport — not a pilot-training syllabus model. "
        "The first version estimates the maximum number of flight and simulator operations your current aircraft, "
        "instructors, and simulators can support in a typical week. A later version will apply weather and "
        "unscheduled-maintenance rates as simple parameters.",
    )
    _p(
        doc,
        "We do not need lesson-by-lesson student progress, stage checks, or “on-track” training metrics. "
        "We need how the airport actually assigns airplanes, CFIs, simulators, and clock time.",
        italic=True,
    )

    _add_heading_bar(doc, "2. How to complete this (about 45 minutes total)")
    _add_table(
        doc,
        ["Part", "What we will do", "Who", "When"],
        [
            ["A", "Walk through the interview questions below", "Dispatch / chief instructor / leadership", "This meeting (20–25 min)"],
            ["B", "Fill the Excel roster tables (or export them)", "Dispatch + maintenance", "This week"],
            ["C", "Export FlightSchedulePro history (12–24 months)", "Whoever owns FSP", "This week if possible"],
        ],
        [0.8, 2.8, 2.0, 1.4],
    )
    _p(
        doc,
        "Priority tags used below:  [Required] = needed for the first capacity model.  "
        "[Parameter] = used for weather / maintenance factors.  [Optional] = improves realism, can wait.",
        size=10,
        italic=True,
        color=GRAY,
    )

    _add_heading_bar(doc, "Part A — Interview questions")
    _p(doc, "A1. Operating hours  [Required]", bold=True, space_after=4)
    _p(doc, "What are typical flight-line / dispatch open and close times on weekdays, Saturday, and Sunday? Do they change by season (e.g., winter night flying)?")
    _p(doc, _blank_line("Weekday"))
    _p(doc, _blank_line("Saturday"))
    _p(doc, _blank_line("Sunday / holiday"))
    _p(doc, _blank_line("Seasonal notes"))

    _p(doc, "A2. How a reservation is blocked  [Required]", bold=True, space_after=4)
    _p(doc, "When someone books an airplane or simulator, how long is the calendar block? Does that include briefing and debrief, or only Hobbs / device time?")
    _p(doc, "Typical block:   [ ] 1.0 hr    [ ] 1.5 hr    [ ] 2.0 hr    [ ] Other: ________")
    _p(doc, "Block includes:  [ ] Brief    [ ] Flight / sim    [ ] Debrief    [ ] Turnaround / fuel")
    _p(doc, _blank_line("Minimum time between two flights on the same airplane (minutes)"))

    _p(doc, "A3. Types of operations we should model  [Required]", bold=True, space_after=4)
    _p(doc, "Please confirm which of these consume airport resources in a normal week. Check all that apply and note anything we missed.")
    _add_table(
        doc,
        ["Operation", "Happens here?", "Usually needs CFI?", "Needs airplane?", "Needs simulator?", "Typical block"],
        [
            ["Dual instruction flight", "Y / N", "Y", "Y", "N", ""],
            ["Solo / rental flight", "Y / N", "N", "Y", "N", ""],
            ["Simulator session", "Y / N", "Y / N", "N", "Y", ""],
            ["Discovery / intro flight", "Y / N", "", "", "", ""],
            ["Other (write in)", "", "", "", "", ""],
        ],
        [1.7, 1.1, 1.2, 1.2, 1.2, 1.0],
    )
    _p(doc, "Must a CFI be present for every simulator session?   [ ] Yes    [ ] No    [ ] Only some lesson types")
    _p(doc, _blank_line("Notes"))

    _p(doc, "A4. Aircraft  [Required]", bold=True, space_after=4)
    _p(doc, "How many training / rental airplanes are on the line today, by type? Which tails are out of service?")
    _p(doc, _blank_line("Counts by type (e.g., 8 × C172, 2 × PA-28)"))
    _p(doc, _blank_line("Tails currently unusable"))
    _p(doc, "Please later complete the Aircraft table in the Excel workbook (tail number, type, in service).")

    _p(doc, "A5. Instructors  [Required]", bold=True, space_after=4)
    _p(doc, "How many CFIs schedule here in a typical week? How many are full-time vs part-time?")
    _p(doc, _blank_line("Full-time count / part-time count"))
    _p(doc, "Daily and weekly teaching limits you actually enforce (FAA and/or school policy):")
    _p(doc, _blank_line("Max hours per CFI per day"))
    _p(doc, _blank_line("Max hours per CFI per week"))
    _p(doc, "Is a customer usually locked to one primary CFI when booking?   [ ] Yes, almost always    [ ] Preferred but flexible    [ ] No, any qualified CFI")
    _p(doc, _blank_line("Which CFIs can teach which aircraft / sim types? (or: “see Excel / FSP qualifications”)"))

    _p(doc, "A6. Simulators  [Required]", bold=True, space_after=4)
    _p(doc, _blank_line("Number of devices, make/model (e.g., FRASCA)"))
    _p(doc, _blank_line("Simulator open hours if different from the flight line"))
    _p(doc, "Can the simulator run when the airport is IFR / weather-cancelled?   [ ] Yes    [ ] No    [ ] Limited")

    _p(doc, "A7. Who is booking — demand, not training progress  [Required]", bold=True, space_after=4)
    _p(doc, "We only need operating load: how many people compete for airplanes and CFIs, and how often they book. We do not need remaining syllabus hours.")
    _p(doc, _blank_line("Active people who book in a typical week (students + renters + other)"))
    _p(doc, _blank_line("Average completed operations per person per week (your best estimate)"))
    _p(doc, _blank_line("Typical mix: % dual / % solo / % sim"))
    _p(doc, "Daily cap on one person (if any):   [ ] None    [ ] 1 flight    [ ] 2    [ ] Other: ________")
    _p(doc, "If you later give us an FSP person list, we can use it as the user roster. A count plus average bookings is enough for the first upper-bound run.")

    _p(doc, "A8. Current throughput (baseline)  [Required]", bold=True, space_after=4)
    _p(doc, "In a recent typical week with decent weather, roughly how many operations finish?")
    _p(doc, _blank_line("Airplane flights completed / week"))
    _p(doc, _blank_line("Simulator sessions completed / week"))
    _p(doc, "Where do you feel the bottleneck is most weeks?   [ ] Airplanes    [ ] CFIs    [ ] Simulators    [ ] Weather    [ ] Maintenance    [ ] Unsure")
    _p(doc, _blank_line("Why?"))

    _p(doc, "A9. Weather  [Parameter] — later used as a single factor ω", bold=True, space_after=4)
    _p(doc, "Who decides a weather cancel? What minima do dual vs solo typically use? We will fit a monthly/hourly flyable rate from your history; a few rules now help us interpret the export.")
    _p(doc, _blank_line("Who cancels (dispatch / CFI / student)"))
    _p(doc, _blank_line("Dual minima (visibility / ceiling / wind) if you have a house rule"))
    _p(doc, _blank_line("Solo / rental minima if different"))
    _p(doc, "If you already know a typical weather-cancel rate, write it here (e.g., “about 25% of booked flights in January”).")
    _p(doc, _blank_line("Rough weather-cancel % by season, if known"))

    _p(doc, "A10. Maintenance  [Required for planned downtime; Parameter for unplanned μ]", bold=True, space_after=4)
    _p(doc, _blank_line("Who schedules 50 / 100 hour and annuals?"))
    _p(doc, _blank_line("Typical planned downtime per trainer per month (hours or days)"))
    _p(doc, _blank_line("Typical unplanned / AOG events: how often, how long"))
    _p(doc, "Can maintenance share a 12-month log of planned vs unplanned downtime by tail?   [ ] Yes    [ ] Summary only    [ ] Not available")

    _p(doc, "A11. Scheduling process today  [Optional, for the Power BI teammates]", bold=True, space_after=4)
    _p(doc, "How far ahead is the book built today?   [ ] Same day    [ ] Next day    [ ] Several days    [ ] A week or more")
    _p(doc, "About how long does a CFI or dispatcher spend building the next day’s book?")
    _p(doc, _blank_line("Minutes / person / day"))
    _p(doc, "Who should receive the week-ahead views we produce?   [ ] Dispatch    [ ] CFIs    [ ] Leadership    [ ] Maintenance")

    _p(doc, "A12. Growth context  [Optional]", bold=True, space_after=4)
    _p(doc, "Leadership has discussed scaling toward about 250 enrolled students. For us that is an operating-load question (more people booking the same fleet), not a training-completion question.")
    _p(doc, "Is 250 the right planning number? Should we treat it as simultaneous active users, or something else?")
    _p(doc, _blank_line("Interpretation of “250 students”"))

    _add_heading_bar(doc, "Part B — Tables to fill in Excel")
    _p(
        doc,
        "Please complete the companion workbook: OSU_Airport_Data_Collection.xlsx. "
        "Each sheet matches one data table in our model. Example rows are labeled EXAMPLE and can be deleted.",
    )
    _add_table(
        doc,
        ["Excel sheet", "What to enter", "Priority"],
        [
            ["2_Operating_Hours", "Open/close by day of week; seasonal exceptions", "Required"],
            ["3_Aircraft", "Every tail: type, in service, notes", "Required"],
            ["4_Instructors", "Each CFI: FT/PT, day/week hour caps, available days", "Required"],
            ["5_Simulators", "Each device: model, hours, CFI required?", "Required"],
            ["6_Operation_Types", "Dual / solo / sim (and any others), block length", "Required"],
            ["7_Capabilities", "Which airplane or CFI can do which operation", "Required if not “anyone can do anything”"],
            ["8_Demand_Summary", "Active bookers and typical weekly bookings", "Required (aggregate is enough)"],
            ["9_Maintenance", "Known planned downtime windows; typical unplanned rate", "Required / Parameter"],
            ["10_Weather_Notes", "Minima and any known cancel rates by month", "Parameter"],
        ],
        [1.8, 3.4, 1.6],
    )

    _add_heading_bar(doc, "Part C — FlightSchedulePro export  [Parameter + baseline]")
    _p(
        doc,
        "If you can export reservations for the last 12–24 months, we can estimate weather and maintenance "
        "factors from your own history and check the model against real completed flights. "
        "A CSV or Excel dump is ideal. Please include cancelled and completed records.",
    )
    _add_table(
        doc,
        ["Field we need", "Why"],
        [
            ["Date and start/end time", "Build the clock grid and utilization"],
            ["Resource: tail number or simulator id", "Fleet / device usage"],
            ["Instructor (if any)", "CFI loading"],
            ["Customer / user id (anonymized is fine)", "How many people book, how often"],
            ["Operation / activity type", "Dual vs solo vs sim"],
            ["Status: completed / cancelled / no-show / moved", "Baseline throughput"],
            ["Cancellation reason (weather, MX, people, other)", "Estimate ω and μ"],
            ["Scheduled vs actual Hobbs or block time, if kept", "True occupancy vs book time"],
        ],
        [3.0, 3.8],
    )
    _p(doc, "If customer names are sensitive, please replace them with anonymous IDs. We do not need grades, stage-check results, or remaining syllabus hours.")

    _add_heading_bar(doc, "What we will do with the answers")
    _p(doc, "1. First model: current aircraft + CFIs + simulators, weather and unplanned MX set to “ideal,” maximize weekly operations.")
    _p(doc, "2. Same model with your weather / MX parameters (or rates we fit from the FSP export).")
    _p(doc, "3. A later simulation layer will draw weather and MX from those empirical rates. That is not part of this request.")
    _p(doc, "4. We will share results with the airport team before they are used in any recommendation.")

    _p(doc, "Thank you. We will only ask for a follow-up if a required table is blank.", italic=True, color=GRAY)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path


def _style_header_row(ws, ncols):
    for col in range(1, ncols + 1):
        cell = ws.cell(1, col)
        cell.fill = XL_HEADER
        cell.font = XL_HEADER_FONT
        cell.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center")
        cell.border = THIN
    ws.row_dimensions[1].height = 28
    ws.freeze_panes = "A2"


def _write_block(ws, title, lines, start_row=1):
    ws.cell(start_row, 1, title).font = XL_TITLE
    ws.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=4)
    r = start_row + 2
    for line in lines:
        ws.cell(r, 1, line)
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=6)
        r += 1
    return r + 1


def _sheet(wb, name, headers, example_rows, note, extra_blank=12, widths=None):
    ws = wb.create_sheet(name)
    ws.cell(1, 1, note).fill = XL_NOTE
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(len(headers), 4))
    ws.row_dimensions[1].height = 36
    ws.cell(1, 1).alignment = Alignment(wrap_text=True, vertical="center")
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(2, col, header)
        cell.fill = XL_HEADER
        cell.font = XL_HEADER_FONT
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
        cell.border = THIN
    for r, row in enumerate(example_rows, start=3):
        for c, value in enumerate(row, start=1):
            cell = ws.cell(r, c, value)
            cell.border = THIN
            if r == 3:
                cell.fill = XL_OPT
    for r in range(3 + len(example_rows), 3 + len(example_rows) + extra_blank):
        for c in range(1, len(headers) + 1):
            ws.cell(r, c).border = THIN
    ws.freeze_panes = "A3"
    for i, header in enumerate(headers, start=1):
        width = 16
        if widths and i <= len(widths):
            width = widths[i - 1]
        else:
            width = min(28, max(14, len(str(header)) + 4))
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.auto_filter.ref = f"A2:{get_column_letter(len(headers))}{2 + extra_blank + len(example_rows)}"
    return ws


def write_excel(path: Path) -> Path:
    wb = Workbook()
    cover = wb.active
    cover.title = "0_Cover"
    cover.cell(1, 1, "OSU Airport Operations Data Collection").font = XL_TITLE
    cover.merge_cells("A1:F1")
    cover_lines = [
        "Companion to the Word survey. ISE 4900 Group 8.",
        "Yellow EXAMPLE rows show the format — delete them before you send the file back.",
        "Red / required sheets: 2–6 and 8. Yellow / parameter sheets: 9–10. Capabilities (7) only if not everyone can do everything.",
        "You may export FlightSchedulePro instead of typing individual users. Anonymized IDs are fine.",
        "We are collecting airport operating data only. Do not include student syllabus progress or grades.",
        "",
        "Sheet",
        "0_Cover — this page",
        "1_Interview_Answers — type answers from the Word interview if easier than handwriting",
        "2_Operating_Hours — open/close by day  [Required]",
        "3_Aircraft — one row per tail  [Required]",
        "4_Instructors — one row per CFI  [Required]",
        "5_Simulators — one row per device  [Required]",
        "6_Operation_Types — dual / solo / sim  [Required]",
        "7_Capabilities — resource × operation  [Required if restricted]",
        "8_Demand_Summary — how many people book, how often  [Required]",
        "9_Maintenance — planned windows + unplanned rate  [Required / Parameter]",
        "10_Weather_Notes — minima and known cancel rates  [Parameter]",
        "11_FSP_Export_Checklist — historical dump  [Parameter + baseline]",
    ]
    for i, line in enumerate(cover_lines, start=3):
        cover.cell(i, 1, line)
        cover.merge_cells(start_row=i, start_column=1, end_row=i, end_column=6)
        if line.startswith("Sheet"):
            cover.cell(i, 1).font = Font(bold=True)
    cover.column_dimensions["A"].width = 110

    interview = wb.create_sheet("1_Interview_Answers")
    interview.cell(1, 1, "Paste or type Part A answers here if you prefer not to hand-write the Word form.").fill = XL_NOTE
    interview.merge_cells("A1:C1")
    for col, h in enumerate(("Question", "Answer", "Priority"), start=1):
        cell = interview.cell(2, col, h)
        cell.fill = XL_HEADER
        cell.font = XL_HEADER_FONT
    qa = [
        ("A1 Weekday open–close", "", "Required"),
        ("A1 Saturday open–close", "", "Required"),
        ("A1 Sunday / holiday", "", "Required"),
        ("A1 Seasonal differences", "", "Required"),
        ("A2 Typical reservation block (hours)", "", "Required"),
        ("A2 Block includes brief / flight / debrief / turnaround?", "", "Required"),
        ("A2 Minimum turnaround on the same airplane (minutes)", "", "Required"),
        ("A3 Simulator requires CFI?", "", "Required"),
        ("A4 Aircraft counts by type", "", "Required"),
        ("A4 Tails currently out of service", "", "Required"),
        ("A5 Full-time / part-time CFI counts", "", "Required"),
        ("A5 Max CFI hours per day", "", "Required"),
        ("A5 Max CFI hours per week", "", "Required"),
        ("A5 Customer locked to one CFI?", "", "Required"),
        ("A6 Simulator count and models", "", "Required"),
        ("A6 Sim hours if different from flight line", "", "Required"),
        ("A6 Sim usable in IFR / weather-out days?", "", "Required"),
        ("A7 Active bookers in a typical week", "", "Required"),
        ("A7 Average operations per person per week", "", "Required"),
        ("A7 Mix dual / solo / sim %", "", "Required"),
        ("A7 Daily cap per person", "", "Required"),
        ("A8 Completed airplane flights / typical week", "", "Required"),
        ("A8 Completed sim sessions / typical week", "", "Required"),
        ("A8 Perceived bottleneck", "", "Required"),
        ("A9 Who makes the weather cancel", "", "Parameter"),
        ("A9 Dual minima", "", "Parameter"),
        ("A9 Solo minima", "", "Parameter"),
        ("A9 Known weather-cancel % by season", "", "Parameter"),
        ("A10 Who schedules inspections", "", "Required"),
        ("A10 Typical planned downtime / trainer / month", "", "Required"),
        ("A10 Typical unplanned / AOG frequency and duration", "", "Parameter"),
        ("A10 MX log available?", "", "Parameter"),
        ("A11 How far ahead is the book built", "", "Optional"),
        ("A11 Minutes spent scheduling per day", "", "Optional"),
        ("A12 Meaning of the 250-student target", "", "Optional"),
    ]
    for i, row in enumerate(qa, start=3):
        for c, value in enumerate(row, start=1):
            cell = interview.cell(i, c, value)
            cell.border = THIN
            if row[2] == "Required":
                interview.cell(i, 3).fill = XL_REQ
            elif row[2] == "Parameter":
                interview.cell(i, 3).fill = XL_OPT
        interview.row_dimensions[i].height = 18
    interview.column_dimensions["A"].width = 56
    interview.column_dimensions["B"].width = 48
    interview.column_dimensions["C"].width = 14
    interview.freeze_panes = "A3"

    _sheet(
        wb,
        "2_Operating_Hours",
        ("day_name", "open_start", "open_end", "flies_this_day", "season_or_notes"),
        (
            ("EXAMPLE Monday", "07:30", "17:30", "Y", "Winter may close earlier"),
            ("Monday", "", "", "Y", ""),
            ("Tuesday", "", "", "Y", ""),
            ("Wednesday", "", "", "Y", ""),
            ("Thursday", "", "", "Y", ""),
            ("Friday", "", "", "Y", ""),
            ("Saturday", "", "", "", ""),
            ("Sunday", "", "", "", ""),
        ),
        "Required. Times as HH:MM. If Saturday/Sunday are closed, put N in flies_this_day. Add extra rows for seasonal calendars if needed.",
        extra_blank=4,
        widths=[22, 14, 14, 16, 40],
    )
    _sheet(
        wb,
        "3_Aircraft",
        ("aircraft_id", "aircraft_type", "in_service", "typical_unplanned_available_mu", "can_do_dual", "can_do_solo", "notes"),
        (
            ("EXAMPLE N123OS", "C172", "Y", "0.90", "Y", "Y", "mu=1 means no unplanned downtime; 0.90 ≈ 10% AOG"),
        ),
        "Required. One row per tail. in_service = Y/N. Leave mu blank if unknown (we will default to 1.0 for the ideal run).",
        widths=[16, 16, 12, 28, 14, 14, 42],
    )
    _sheet(
        wb,
        "4_Instructors",
        (
            "instructor_id",
            "name",
            "full_or_part_time",
            "daily_hour_limit",
            "weekly_hour_limit",
            "typical_days_on",
            "can_teach_dual",
            "can_teach_sim",
            "locked_primary_students_only",
            "notes",
        ),
        (
            ("EXAMPLE CFI01", "Jane Doe", "FT", "8", "36", "Mon-Fri", "Y", "Y", "N", "School or FAA limit, whichever is tighter"),
        ),
        "Required. Hour limits are the rules you actually enforce. If customers are not locked to one CFI, put N.",
        widths=[16, 18, 16, 16, 18, 18, 14, 14, 26, 36],
    )
    _sheet(
        wb,
        "5_Simulators",
        ("simulator_id", "name_or_model", "in_service", "open_start", "open_end", "cfi_required", "usable_when_weather_out", "notes"),
        (
            ("EXAMPLE SIM1", "FRASCA", "Y", "07:30", "21:00", "Y", "Y", ""),
        ),
        "Required. If sim hours match the flight line, you may leave open_start/open_end blank.",
        widths=[16, 20, 12, 14, 14, 14, 24, 36],
    )
    _sheet(
        wb,
        "6_Operation_Types",
        (
            "operation_id",
            "name",
            "kind",
            "block_hours",
            "requires_instructor",
            "requires_aircraft",
            "requires_simulator",
            "include_in_model",
            "notes",
        ),
        (
            ("EXAMPLE DUAL", "Dual instruction flight", "air_dual", "2.0", "Y", "Y", "N", "Y", "kind must be air_dual, air_solo, or sim"),
            ("SOLO", "Solo or rental", "air_solo", "", "N", "Y", "N", "Y", ""),
            ("SIM", "Simulator session", "sim", "", "Y", "N", "Y", "Y", ""),
        ),
        "Required. kind must be air_dual, air_solo, or sim. block_hours is the calendar occupancy, not only Hobbs.",
        extra_blank=8,
        widths=[16, 26, 14, 14, 20, 18, 20, 16, 40],
    )
    _sheet(
        wb,
        "7_Capabilities",
        ("resource_type", "resource_id", "operation_id", "qualified"),
        (
            ("EXAMPLE aircraft", "N123OS", "DUAL", "Y"),
            ("instructor", "CFI01", "SIM", "Y"),
        ),
        "Fill only if some airplanes or CFIs cannot do some operations. If everyone is qualified for everything, leave this sheet blank.",
        widths=[16, 16, 16, 12],
    )
    _sheet(
        wb,
        "8_Demand_Summary",
        (
            "group_name",
            "active_people_typical_week",
            "avg_ops_per_person_per_week",
            "pct_dual",
            "pct_solo",
            "pct_sim",
            "daily_cap_per_person",
            "notes",
        ),
        (
            ("EXAMPLE all active bookers", "120", "2.0", "60", "25", "15", "2", "Counts, not syllabus stages"),
        ),
        "Required. Aggregate is enough. Do not send remaining lesson lists. If you export FSP users, we can replace this sheet.",
        extra_blank=8,
        widths=[24, 26, 28, 12, 12, 12, 22, 36],
    )
    _sheet(
        wb,
        "9_Maintenance",
        ("aircraft_id", "downtime_type", "typical_or_dated", "day_or_month", "start", "end", "hours_or_days", "notes"),
        (
            ("EXAMPLE N123OS", "planned_100hr", "typical", "monthly", "", "", "8 hours", ""),
            ("N123OS", "unplanned_AOG", "typical", "monthly", "", "", "0.5 days", "Used later as mu"),
        ),
        "Required for known planned downtime. Unplanned rows feed the mu parameter. Dated windows (next week’s 100-hour) can be listed as dated.",
        extra_blank=15,
        widths=[16, 18, 16, 16, 12, 12, 16, 36],
    )
    _sheet(
        wb,
        "10_Weather_Notes",
        ("period", "operation_kind", "flyable_or_cancel_rate", "rate_meaning", "visibility_sm", "ceiling_ft", "wind_kt", "notes"),
        (
            ("EXAMPLE January", "air_dual", "0.25", "cancel_rate", "", "", "", "If you only know “about 1 in 4 January duals cancel for weather”"),
            ("Annual", "air_solo", "", "unknown_use_FSP", "", "", "", ""),
        ),
        "Parameter sheet. Leave blank if you will give us FSP cancel reasons instead. We will not put weather inside the optimizer as a nonlinear term.",
        extra_blank=16,
        widths=[18, 16, 22, 20, 14, 12, 12, 48],
    )
    _sheet(
        wb,
        "11_FSP_Export_Checklist",
        ("item", "included", "file_name_or_notes"),
        (
            ("Date + start/end time", "", ""),
            ("Tail number or simulator id", "", ""),
            ("Instructor id", "", ""),
            ("Customer id (anonymized OK)", "", ""),
            ("Activity / operation type", "", ""),
            ("Status: completed / cancelled / no-show / moved", "", ""),
            ("Cancellation reason", "", ""),
            ("Scheduled vs actual time if available", "", ""),
            ("Export window (e.g., 2024-01 to 2025-12)", "", ""),
        ),
        "Parameter + baseline. Check included = Y when the export contains that field. Attach the file in the same email as this workbook.",
        extra_blank=2,
        widths=[48, 12, 48],
    )

    yesno = DataValidation(type="list", formula1='"Y,N"', allow_blank=True)
    wb["3_Aircraft"].add_data_validation(yesno)
    yesno.add("C3:F40")
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


if __name__ == "__main__":
    word_path = DATA / "OSU_Airport_Data_Survey.docx"
    excel_path = DATA / "OSU_Airport_Data_Collection.xlsx"
    write_word(word_path)
    write_excel(excel_path)
    print(word_path)
    print(excel_path)
