<p align="center"><img src="docs/social.png" alt="Four orders worth 1,400 become six rows worth 2,300 after a merge" width="100%"></p>

# JoinGuard

**See what a merge will do to your total, before you trust it.** Put in two CSV files, choose the matching column, and JoinGuard shows how many rows you will get, how much the total will change, and which keys cause it.

It is one HTML file. It has no dependencies, needs no installation and works without internet. Your files stay on your computer: the page's own security policy blocks it from sending anything.

<p align="center"><img src="docs/page.png" alt="JoinGuard showing the example: 6 joined rows, original total 1,400, joined total 2,300, change +900" width="100%"></p>

## The mistake it catches

You have four orders and a product list. The list has P01 twice, because somebody renamed the product.

| | Rows | Total |
|---|---:|---:|
| Orders | 4 | 1,400 |
| Orders merged with products | 6 | **2,300** |

Both P01 orders were copied, so the total grew by 900 that was never sold. SQL, pandas and Power Query all do this without an error, because it is what a join is meant to do.

## Try it

1. [Download the project](https://github.com/rahulgxc-bot/joinguard/archive/refs/heads/main.zip), unzip it and open `index.html` in a browser.
2. Press **Load example** to see the case above.
3. Choose your own two files. File A holds the amounts, file B is the list you look things up in.

`examples/messy-orders.csv` and `examples/messy-products.csv` show the harder cases: a key with a space at the end, a small letter, Indian commas and a missing amount.

## What it shows

- **Rows and total after the merge**, for a left join or an inner join.
- **Keys to review:** duplicates in A or B, keys missing from either side, and blank keys.
- **Near misses:** `P02` and `P02␠` look the same on screen but do not match. JoinGuard shows up to five such pairs. You can choose to trim the spaces, and it never changes a key without telling you.
- **Missing amounts**, counted and left out of the total.
- **A CSV report** of all this, to keep or to send.

It reads amounts such as `1250.50`, `1,250.50`, `1,00,000`, `₹500`, `$5` and `Rs. 10`. When an amount could mean two things, such as `1,2` or `1.234,50`, it stops and names the row instead of guessing.

## How it was checked

`tests/test_joinguard.py` opens the page in a real browser, with the network switched off, and runs 125 checks:

- 80 merges of random tables, compared with pandas: same rows and same total each time
- 24 ways to write an amount, 12 accepted and 12 refused
- spaces, capitals, blank keys, empty rows, old Excel encoding, broken files and the report
- 100,000 rows on each side
- no request left the page

```
pip install pandas playwright
playwright install chromium
python tests/test_joinguard.py
```

It was tested in Chrome only. Safari and Firefox have not been tried.

## What it does not do

- It reads CSV files, not `.xlsx`. In Excel, use *Save As* and choose *CSV UTF-8*.
- It matches on one column in each file.
- It adds up one amount column, from file A.
- Amounts can have up to two decimal places, and a negative in brackets, such as `(500)`, is refused.
- It shows the result of the merge. It does not write the merged file.

Blank keys never match here. pandas does match empty keys with each other, so clean those first if you use it.

## Found a wrong number?

Please [open an issue](https://github.com/rahulgxc-bot/joinguard/issues) with two small made-up files that show it. Do not post real data.

Made with help from AI. MIT licence.
