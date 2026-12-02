from pathlib import Path

from excel_io import write_input_template


if __name__ == "__main__":
    path = Path(__file__).resolve().parent / "data" / "input_template.xlsx"
    write_input_template(path)
    print(path)
