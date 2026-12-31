"""Runs index.html in a real browser and compares its results with pandas.

    pip install pandas playwright && playwright install chromium
    python tests/test_joinguard.py
"""
import csv, itertools, os, pathlib, random, tempfile
import pandas as pd
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
TMP = pathlib.Path(tempfile.mkdtemp())
count = itertools.count()
passed = 0


def ok(name, condition, detail=""):
    global passed
    if not condition:
        raise SystemExit(f"FAILED: {name} {detail}")
    passed += 1


def write(rows, enc="utf-8", raw=None):
    path = TMP / f"f{next(count)}.csv"
    if raw is not None:
        path.write_bytes(raw)
    else:
        with open(path, "w", encoding=enc, newline="") as f:
            csv.writer(f).writerows(rows)
    return str(path)


with sync_playwright() as p:
    exe = os.environ.get("CHROME")
    browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
    # offline=True: any attempt to use the network would fail and show up below
    page = browser.new_context(offline=True, accept_downloads=True).new_page()
    problems, requests = [], []
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.goto((ROOT / "index.html").as_uri())
    page.on("request", lambda r: requests.append(r.url))

    def message():
        return page.inner_text("#msg")

    def pick(which, path):
        with page.expect_file_chooser() as chooser:
            page.click("#f" + which)
        chooser.value.set_files(path)
        for _ in range(400):  # the page's own security policy blocks wait_for_function
            if message() or page.locator("#k" + which + " option").count():
                return
            page.wait_for_timeout(20)

    def run(a, b, mode="left", trim=False):
        """[joined rows, original total, joined total, change] or the message shown"""
        pick("a", a)
        if message():
            return message()
        pick("b", b)
        if message():
            return message()
        page.select_option("#mode", mode)
        page.set_checked("#trim", trim)
        page.click("#run")
        if page.is_hidden("#results"):
            return message()
        cells = page.eval_on_selector_all("#stats>div", "e=>e.map(d=>d.lastChild.textContent)")
        return [float(c.replace(",", "")) for c in cells]

    # 1. Random tables against pandas
    random.seed(1)
    for i in range(40):
        keys = ["007", "7", "A,1", 'x"y', "प्रिया", " P1", "P1", "p1", "=1+1"]
        keys += [f"K{n}" for n in range(random.choice([3, 30]))]
        A = [[random.choice(keys), random.randint(-50000, 900000) / 100] for _ in range(random.randint(1, 300))]
        B = [[random.choice(keys), "n"] for _ in range(random.randint(1, 120))]
        fa = write([["Key", "Amount"]] + [[k, f"{v:.2f}"] for k, v in A])
        fb = write([["Key", "Name"]] + B)
        for mode in ("left", "inner"):
            got = run(fa, fb, mode)
            want = pd.DataFrame(A, columns=["k", "v"]).merge(pd.DataFrame(B, columns=["k", "n"]), on="k", how=mode)
            ok(f"pandas {i} {mode}", got[0] == len(want) and abs(got[2] - want.v.sum()) < 0.005, f"{got} {len(want)} {want.v.sum()}")

    # 2. Amounts
    one = write([["Key", "Name"], ["P1", "x"]])
    good = {"1,00,000": 100000, "12,34,567": 1234567, "1,250.50": 1250.5, "1,234,567.89": 1234567.89, "₹500": 500, "₹ 5": 5,
            "$5": 5, "Rs. 10": 10, "Rs 20": 20, "-₹5": -5, "-3.5": -3.5, "": 0}
    for text, value in good.items():
        got = run(write([["Key", "Amount"], ["P1", text]]), one)
        ok(f"amount {text!r}", got[1] == value, got)
    for text in ("1,2", "12,34", "1,00,00", "1.234,50", "1.2.3", "5 6", "Rs", "€5", "1e5", "--5", "1.255", "(500)"):
        got = run(write([["Key", "Amount"], ["P1", "1"], ["P1", text]]), one)
        ok(f"refused {text!r}", isinstance(got, str) and "row 3" in got, got)

    # 3. Empty rows, blank amounts, blank keys
    got = run(write([["Key", "Amount"], ["P1", "5"], ["P1", ""], ["", "7"], ["", ""]]), write([["Key", "N"], ["P1", "x"], ["", "y"]]))
    ok("blanks", got == [3, 12, 12, 0], got)
    ok("blank amounts counted", "Missing amounts in A: 1" in page.inner_text("#note"))

    # 4. Keys that differ only by a space or a capital
    fa, fb = write([["Key", "Amount"], ["P1 ", "5"], ["p1", "7"], ["P1", "1"]]), write([["Key", "N"], ["P1", "x"], ["P1", "y"]])
    ok("exact keys", run(fa, fb) == [4, 13, 14, 1])
    ok("warning", '"P1 " vs "P1"' in page.inner_text("#warn"))
    ok("trimmed keys", run(fa, fb, trim=True) == [5, 13, 19, 6])

    # 5. File formats
    got = run(write(None, raw="Key,Amount\ncafé,5\n".encode("cp1252")), write([["Key", "N"], ["café", "x"]]))
    ok("old Excel encoding", got == [1, 5, 5, 0] and "Windows-1252" in page.inner_text("#na"), got)
    for name, raw, words in (("semicolons", b"Key;Amount\nP1;5\n", "semicolons"), ("tabs", b"Key\tAmount\nP1\t5\n", "tabs"), ("empty", b"", "Empty file"),
                             ("not a CSV", b"PK\x03\x04\x00\x00", "Cannot read"), ("open quote", b'Key,Amount\n"P1,5\n', "Unclosed quote"), ("short row", b"Key,Amount\nP1\n", "record 2")):
        got = run(write(None, raw=raw), one)
        ok(name, isinstance(got, str) and words in got, got)

    # 6. A changed file with the same name is read again
    same = write([["Key", "Amount"], ["P1", "10"]])
    ok("first read", run(same, one)[1] == 10)
    pathlib.Path(same).write_text("Key,Amount\nP1,24\n")
    pick("a", same)
    ok("old result cleared", page.is_hidden("#results"))
    page.click("#run")
    ok("second read", run(same, one)[1] == 24)

    # 7. Example files and the report
    ok("example", run(str(ROOT / "examples/orders.csv"), str(ROOT / "examples/products.csv")) == [6, 1400, 2300, 900])
    ok("messy example", run(str(ROOT / "examples/messy-orders.csv"), str(ROOT / "examples/messy-products.csv"), trim=True) == [5, 101550.5, 101550.5, 0])
    run(write([["Key", "Amount"], ["=1+1", "5"]]), one)
    with page.expect_download() as d:
        page.click("#save")
    d.value.save_as(TMP / "report.csv")
    ok("report cannot start a formula", "\"'=1+1\"" in (TMP / "report.csv").read_text(encoding="utf-8-sig"))

    # 8. 100,000 rows on each side
    fa = write([["Key", "Amount"]] + [[f"K{i % 5000}", "1.10"] for i in range(100000)])
    fb = write([["Key", "N"]] + [[f"K{i % 4000}", "x"] for i in range(100000)])
    ok("100,000 rows", run(fa, fb)[0] == 2020000)

    ok("no script errors", not problems, problems)
    outside = [u for u in requests if not u.startswith(("blob:", "file:"))]
    ok("nothing sent", not outside, outside)
    browser.close()
print(f"{passed} checks passed")
