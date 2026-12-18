`to_csv` in `reports/export.py` only writes the header line. Please finish it so that:

1. the header comes from the first row's keys, in order, and every row's values follow that order;
2. values are quoted per RFC 4180: any value containing a comma, a double quote or a newline is wrapped in double quotes, with embedded quotes doubled;
3. `None` is written as an empty value;
4. when the rows have an `amount` key, a final row is added with `TOTAL` in the first column, the sum of all amounts in the `amount` column, and every other cell empty (for columns `id,name,amount` it is `TOTAL,,<sum>`).

Rows are separated by `\n`, as today. Tests run with `python3 -m unittest discover -s tests`.
