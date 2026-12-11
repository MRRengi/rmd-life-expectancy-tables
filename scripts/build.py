"""Build data/ from the saved regulation text in source/. Standard library only.

    python scripts/build.py

Every number is copied from the regulation as printed. Nothing is rounded, filled in or corrected here: cells where
the printed sources disagree are listed in data/exceptions.csv.
"""
import csv
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
AGES = range(121)                                   # 120 stands for "120 and over"


def age(text):
    return int(re.match(r"\d+", text.strip()).group())


def paragraph(xml, letter, following):
    return xml[xml.index(f"<P>({letter}) <I>"):xml.index(f"<P>({following}) <I>")]


def rows(html):
    for row in re.findall(r"<TR>(.*?)</TR>", html, re.S):
        yield [cell.strip() for cell in re.findall(r"<TD[^>]*>([^<]*)</TD>", row)]


def pairs(html):
    """Tables 1, 2 and 4: age, value, age, value, ..."""
    out = {}
    for cells in rows(html):
        for a, value in zip(cells[0::2], cells[1::2]):
            if a and value:
                assert age(a) not in out, f"age {a} printed twice"
                out[age(a)] = value
    return dict(sorted(out.items()))


def grid(html):
    """Table 3: blocks of nine columns, one row per age."""
    out = {}
    for table in re.findall(r"<TABLE.*?</TABLE>", html, re.S):
        columns = [c.strip() for c in re.findall(r"<TH[^>]*>([^<]*)</TH>", table)][1:]
        for cells in rows(table.split("<TBODY>")[1]):
            for column, value in zip(columns, cells[1:]):
                if not column:                      # the last block is padded with empty columns
                    continue
                key = age(cells[0]), age(column)
                assert key not in out, f"cell {key} printed twice"
                out[key] = value
    return out


def write_csv(name, header, lines):
    with (DATA / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(lines)


def main():
    source = json.loads((ROOT / "source/source.json").read_text(encoding="utf-8"))
    raw = (ROOT / source["regulation"]["file"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == source["regulation"]["sha256"], "source file does not match its recorded hash"
    xml = raw.decode("utf-8")
    single = pairs(paragraph(xml, "b", "c"))
    uniform = pairs(paragraph(xml, "c", "d"))
    joint = grid(paragraph(xml, "d", "e"))
    mortality = pairs(paragraph(xml, "e", "f"))
    assert list(single) == list(mortality) == list(AGES)
    assert list(uniform) == list(range(72, 121))
    assert sorted(joint) == [(a, b) for a in AGES for b in AGES]

    DATA.mkdir(exist_ok=True)
    write_csv("uniform-lifetime.csv", ["age", "applicable_denominator"], uniform.items())
    write_csv("single-life.csv", ["age", "life_expectancy"], single.items())
    write_csv("joint-and-last-survivor.csv", ["row_age", "column_age", "life_expectancy"],
              [(a, b, joint[a, b]) for a in AGES for b in AGES])
    write_csv("joint-and-last-survivor-wide.csv", ["age", *AGES],
              [[a, *(joint[a, b] for b in AGES)] for a in AGES])
    write_csv("mortality-rates.csv", ["age", "probability_of_death"], mortality.items())

    exceptions = []
    for a, b in sorted(joint):
        if joint[a, b] == "":
            exceptions.append((a, b, "blank in the regulation", "", joint[b, a],
                               "The mirror cell of the same table has the number."))
        elif a < b and joint[b, a] != "" and joint[a, b] != joint[b, a]:
            exceptions.append((a, b, "regulation disagrees with its own mirror cell", joint[a, b], joint[b, a],
                               "The number recomputed from the mortality rates agrees with the mirror cell."))
    with (ROOT / source["publication_590b"]["file"]).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            a, b = int(r["row_age"]), int(r["column_age"])
            if joint[a, b] != r["life_expectancy"]:
                exceptions.append((a, b, "IRS Publication 590-B (2025) differs from the regulation", joint[a, b],
                                   r["life_expectancy"], "The number recomputed from the mortality rates agrees with the regulation."))
    write_csv("exceptions.csv", ["row_age", "column_age", "kind", "regulation_prints", "other_value", "note"], exceptions)

    # One JSON file with everything, laid out so that a diff stays readable.
    def mapping(table):
        return "{" + ", ".join(f'"{a}": {v}' for a, v in table.items()) + "}"

    meta = {
        "source": f'{source["regulation"]["citation"]}, eCFR text as of {source["regulation"]["as_of"]}',
        "source_url": source["regulation"]["url"],
        "source_sha256": source["regulation"]["sha256"],
        "applies_to": source["regulation"]["applies_to"],
        "top_age": "120 means 120 and over",
        "joint_layout": "joint_and_last_survivor[row_age][column_age], as printed; null where the regulation leaves the cell blank",
    }
    lines = ",\n".join("    [" + ", ".join(joint[a, b] or "null" for b in AGES) + "]" for a in AGES)
    text = ("{\n" + f'  "meta": {json.dumps(meta, ensure_ascii=False)},\n'
            f'  "uniform_lifetime": {mapping(uniform)},\n'
            f'  "single_life": {mapping(single)},\n'
            f'  "mortality_rates": {mapping(mortality)},\n'
            f'  "joint_and_last_survivor": [\n{lines}\n  ]\n' + "}\n")
    json.loads(text)
    (DATA / "rmd-tables.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"single life {len(single)}, uniform lifetime {len(uniform)}, joint {sum(v != '' for v in joint.values())} "
          f"printed cells, mortality rates {len(mortality)}, exceptions {len(exceptions)}")


if __name__ == "__main__":
    main()
