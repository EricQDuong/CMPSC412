#!/usr/bin/env python3
"""
CMPSC 412 - Lab 8: Which data structure works better?

Stores the OpenML EMPLOYEE dataset (id 46557, 100,000 employees, 16 columns)
in four data structures:

    1. List            - Python list (a dynamic array of references)
    2. Dictionary      - Python dict (a hash table) keyed by Employee_ID
    3. BST             - binary search tree keyed by Employee_ID (written below)
    4. Linked List     - singly linked list with head + tail pointers (written below)

and measures, with time.perf_counter_ns():

    Table-1  printing every element of each structure
    Table-2  finding a random Employee_ID          (5 trials, same ID for all 4)
    Table-3  inserting a random new employee       (5 trials, same record for all 4)
    Table-4  deleting a random Employee_ID         (5 trials, same ID for all 4)

HOW TO RUN
    1. Download the dataset (OpenML id 46557). Either file works:
         Parquet: https://data.openml.org/datasets/0004/46557/dataset_46557.pq
                  (reading it needs:  pip install pyarrow)
         ARFF:    the "download" button on
                  https://www.openml.org/search?type=data&status=active&id=46557
    2. Put the file in the same folder as this script, then run
           python lab8_data_structures.py
       or point at the file directly:
           python lab8_data_structures.py path/to/dataset_46557.pq

OPTIONS
    --screen      print all records to the terminal instead of to text files
                  (400,000 lines - slow, and the time is then mostly the terminal's)
    --seed N      reuse the same random choices as an earlier run
    --trials N    number of trials for Tables 2-4 (default 5)
    --rows N      only use the first N rows (handy for a quick test)

Everything the program prints to the screen is also saved in
lab8_output/lab8_results.txt, and the printed records for Table-1 are in
lab8_output/print_<structure>.txt.

Requires Python 3.7+. No extra packages, unless you load the Parquet file
(that needs pyarrow).
"""

import argparse
import gc
import itertools
import math
import os
import random
import sys
import time

KEY = "Employee_ID"   # every structure is searched / ordered by this field
DATASET_URL = "https://www.openml.org/search?type=data&status=active&id=46557"


# =============================================================================
# 1. LOADING THE DATASET
# =============================================================================

def _to_number(text):
    """'42' -> 42, '42.5' -> 42.5, 'nan' -> None, anything else stays text."""
    try:
        value = float(text)
    except ValueError:
        return text
    if value != value:                       # NaN means "missing"
        return None
    looks_like_int = "." not in text and "e" not in text.lower()
    return int(value) if looks_like_int else value


def _parse_attribute(line):
    """'@ATTRIBUTE Employee_ID NUMERIC' -> ('Employee_ID', 'NUMERIC')."""
    rest = line[len("@attribute"):].strip()
    if rest[:1] in ("'", '"'):               # quoted attribute name
        quote = rest[0]
        end = rest.find(quote, 1)
        return rest[1:end], rest[end + 1:].strip()
    parts = rest.split(None, 1)
    return parts[0], (parts[1] if len(parts) > 1 else "")


def _split_arff_row(line):
    """Split one ARFF data line into a list of (text, was_quoted) pairs.

    ARFF quotes string values that contain spaces/commas, e.g.
        7,'Mary O\\'Neil',HR,?
    Backslash escapes a character inside quotes. An unquoted ? means missing.
    """
    fields = []
    i, n = 0, len(line)
    while i <= n:
        while i < n and line[i] in " \t":            # skip spaces before a value
            i += 1
        if i < n and line[i] in ("'", '"'):          # quoted value
            quote = line[i]
            i += 1
            chars = []
            while i < n and line[i] != quote:
                if line[i] == "\\" and i + 1 < n:
                    i += 1
                chars.append(line[i])
                i += 1
            i += 1                                   # closing quote
            while i < n and line[i] != ",":          # anything up to the comma
                i += 1
            fields.append(("".join(chars), True))
        else:                                        # unquoted value
            comma = line.find(",", i)
            if comma == -1:
                comma = n
            fields.append((line[i:comma].strip(), False))
            i = comma
        i += 1                                       # step past the comma
    return fields


def load_arff(path):
    names, numeric, records, bad_rows = [], [], [], 0
    in_data = False
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("%"):
                continue
            if not in_data:
                lower = line.lower()
                if lower.startswith("@attribute"):
                    name, typ = _parse_attribute(line)
                    names.append(name)
                    first_word = typ.split()[0].lower() if typ else ""
                    numeric.append(first_word in ("numeric", "real", "integer"))
                elif lower.startswith("@data"):
                    in_data = True
                continue
            fields = _split_arff_row(line)
            if len(fields) != len(names):
                bad_rows += 1
                continue
            record = {}
            for name, is_num, (text, quoted) in zip(names, numeric, fields):
                if not quoted and text in ("?", ""):
                    record[name] = None
                elif is_num:
                    record[name] = _to_number(text)
                else:
                    record[name] = text
            records.append(record)
    return records, bad_rows


def load_csv(path):
    import csv
    missing = {"", "?", "nan", "na", "n/a", "null", "none"}
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        columns = [c for c in (reader.fieldnames or []) if c]
    # A column is numeric if every non-missing value parses as a number.
    numeric_cols = set()
    for col in columns:
        has_value, all_numbers = False, True
        for row in rows:
            v = (row.get(col) or "").strip()
            if v.lower() in missing:
                continue
            has_value = True
            try:
                float(v)
            except ValueError:
                all_numbers = False
                break
        if has_value and all_numbers:
            numeric_cols.add(col)
    records = []
    for row in rows:
        record = {}
        for col in columns:
            v = (row.get(col) or "").strip()
            if v.lower() in missing:
                record[col] = None
            elif col in numeric_cols:
                record[col] = _to_number(v)
            else:
                record[col] = v
        records.append(record)
    return records, 0


def load_parquet(path):
    """Read a .pq file (OpenML's Parquet copy). Needs:  pip install pyarrow"""
    try:
        import pyarrow.parquet as pq
    except ImportError:
        sys.exit("Reading a .pq file needs the pyarrow package.\n"
                 "Install it with:   pip install pyarrow\n"
                 "then run this program again.")
    records = pq.read_table(path).to_pylist()     # list of {column: value} dicts
    for record in records:                        # treat NaN as missing, like '?' in ARFF
        for col, value in record.items():
            if isinstance(value, float) and value != value:
                record[col] = None
    return records, 0


def find_dataset(cli_path):
    """Use the path given on the command line, or look next to this script."""
    if cli_path:
        if not os.path.isfile(cli_path):
            sys.exit(f"File not found: {cli_path}")
        return cli_path
    folders = dict.fromkeys([os.getcwd(), os.path.dirname(os.path.abspath(__file__))])
    candidates = []
    for folder in folders:
        for fname in os.listdir(folder):
            lower = fname.lower()
            if lower.endswith((".arff", ".csv", ".pq", ".parquet")):
                preferred = "employee" in lower or "46557" in lower
                candidates.append((0 if preferred else 1, os.path.join(folder, fname)))
    if not candidates:
        sys.exit("Could not find the dataset file.\n"
                 f"Download it from {DATASET_URL}\n"
                 "and put EMPLOYEE.arff (or a .csv / .pq) next to this script.")
    return sorted(candidates)[0][1]


def load_dataset(path):
    lower = path.lower()
    if lower.endswith(".arff"):
        records, bad = load_arff(path)
    elif lower.endswith(".csv"):
        records, bad = load_csv(path)
    elif lower.endswith((".pq", ".parquet")):
        records, bad = load_parquet(path)
    else:
        sys.exit("Unsupported file type - use .arff, .csv or .pq")
    if not records:
        sys.exit("The dataset file contained no rows.")

    # Make sure the ID column is called exactly Employee_ID.
    columns = list(records[0].keys())
    if KEY not in columns:
        match = next((c for c in columns
                      if c.strip().lower().replace(" ", "_") == KEY.lower()), None)
        if match is None:
            sys.exit(f"No '{KEY}' column found. Columns are: {columns}")
        records = [{(KEY if c == match else c): v for c, v in r.items()} for r in records]

    # IDs must be integers and unique, otherwise the structures would disagree.
    seen, clean, dropped = set(), [], 0
    for r in records:
        try:
            emp_id = int(r[KEY])
        except (TypeError, ValueError):
            dropped += 1
            continue
        if emp_id in seen:
            dropped += 1
            continue
        r[KEY] = emp_id
        seen.add(emp_id)
        clean.append(r)
    if not clean:
        sys.exit(f"No usable integer {KEY} values were found.")
    return clean, bad + dropped


# =============================================================================
# 2. THE FOUR DATA STRUCTURES  (same interface: insert / find / delete / iterate)
# =============================================================================

class ListStore:
    """Python list. Records are kept in insertion order; search is linear."""
    name = "List"

    def __init__(self):
        self.items = []

    def insert(self, record):                 # append at the end: amortized O(1)
        self.items.append(record)

    def find(self, emp_id):                   # linear search: O(n)
        for record in self.items:
            if record[KEY] == emp_id:
                return record
        return None

    def delete(self, emp_id):                 # search O(n) + shift the rest left O(n)
        items = self.items
        for i, record in enumerate(items):
            if record[KEY] == emp_id:
                del items[i]
                return True
        return False

    def __iter__(self):
        return iter(self.items)

    def __len__(self):
        return len(self.items)

    def position(self, emp_id):               # helper for the report (not timed)
        for i, record in enumerate(self.items):
            if record[KEY] == emp_id:
                return i + 1
        return None


class DictStore:
    """Python dict = hash table. Key = Employee_ID, value = the record."""
    name = "Dictionary"

    def __init__(self):
        self.table = {}

    def insert(self, record):                 # hash the key, store: average O(1)
        self.table[record[KEY]] = record

    def find(self, emp_id):                   # hash the key, jump to slot: average O(1)
        return self.table.get(emp_id)

    def delete(self, emp_id):                 # average O(1)
        return self.table.pop(emp_id, None) is not None

    def __iter__(self):                       # dicts keep insertion order (3.7+)
        return iter(self.table.values())

    def __len__(self):
        return len(self.table)


class _TreeNode:
    __slots__ = ("key", "record", "left", "right")

    def __init__(self, key, record):
        self.key = key
        self.record = record
        self.left = None
        self.right = None


class BSTStore:
    """Unbalanced binary search tree keyed by Employee_ID.

    Every operation is written iteratively (no recursion), so a tall tree
    cannot hit Python's recursion limit.
    """
    name = "BST"

    def __init__(self):
        self.root = None
        self.size = 0

    def insert(self, record):                 # walk down one path: O(height)
        key = record[KEY]
        new = _TreeNode(key, record)
        if self.root is None:
            self.root = new
            self.size = 1
            return True
        node = self.root
        while True:
            if key < node.key:
                if node.left is None:
                    node.left = new
                    break
                node = node.left
            elif key > node.key:
                if node.right is None:
                    node.right = new
                    break
                node = node.right
            else:                             # duplicate ID: replace the record
                node.record = record
                return False
        self.size += 1
        return True

    def find(self, emp_id):                   # O(height)
        node = self.root
        while node is not None:
            if emp_id == node.key:
                return node.record
            node = node.left if emp_id < node.key else node.right
        return None

    def delete(self, emp_id):                 # O(height)
        parent, node = None, self.root
        while node is not None and node.key != emp_id:
            parent = node
            node = node.left if emp_id < node.key else node.right
        if node is None:
            return False

        if node.left is not None and node.right is not None:
            # Two children: copy the in-order successor (smallest key in the
            # right subtree) into this node, then remove the successor instead.
            succ_parent, succ = node, node.right
            while succ.left is not None:
                succ_parent, succ = succ, succ.left
            node.key, node.record = succ.key, succ.record
            parent, node = succ_parent, succ

        # Now node has at most one child: link that child to node's parent.
        child = node.left if node.left is not None else node.right
        if parent is None:
            self.root = child
        elif parent.left is node:
            parent.left = child
        else:
            parent.right = child
        self.size -= 1
        return True

    def __iter__(self):                       # in-order traversal = sorted by ID
        stack, node = [], self.root
        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left
            node = stack.pop()
            yield node.record
            node = node.right

    def __len__(self):
        return self.size

    def height(self):                         # number of levels (helper, not timed)
        if self.root is None:
            return 0
        levels, level = 0, [self.root]
        while level:
            levels += 1
            level = [c for n in level for c in (n.left, n.right) if c is not None]
        return levels

    def depth(self, emp_id):                  # nodes visited to reach emp_id (root = 1)
        node, steps = self.root, 0
        while node is not None:
            steps += 1
            if emp_id == node.key:
                return steps
            node = node.left if emp_id < node.key else node.right
        return steps                          # for a missing key: where it would go


class _ListNode:
    __slots__ = ("record", "next")

    def __init__(self, record):
        self.record = record
        self.next = None


class LinkedListStore:
    """Singly linked list with head and tail pointers."""
    name = "Linked List"

    def __init__(self):
        self.head = None
        self.tail = None
        self.size = 0

    def insert(self, record):                 # append at tail: O(1) thanks to tail pointer
        node = _ListNode(record)
        if self.tail is None:
            self.head = self.tail = node
        else:
            self.tail.next = node
            self.tail = node
        self.size += 1

    def find(self, emp_id):                   # follow next pointers: O(n)
        node = self.head
        while node is not None:
            if node.record[KEY] == emp_id:
                return node.record
            node = node.next
        return None

    def delete(self, emp_id):                 # search O(n), then unlink O(1)
        prev, node = None, self.head
        while node is not None and node.record[KEY] != emp_id:
            prev, node = node, node.next
        if node is None:
            return False
        if prev is None:
            self.head = node.next
        else:
            prev.next = node.next
        if node is self.tail:
            self.tail = prev
        self.size -= 1
        return True

    def __iter__(self):
        node = self.head
        while node is not None:
            yield node.record
            node = node.next

    def __len__(self):
        return self.size


# =============================================================================
# 3. TIMING AND OUTPUT HELPERS
# =============================================================================

def time_call(func, *args):
    """Run func(*args) once; return (result, elapsed nanoseconds).

    The garbage collector is paused during the measurement (as Python's own
    timeit module does) so a random GC pause doesn't land inside one timing.
    """
    gc_was_on = gc.isenabled()
    gc.disable()
    try:
        start = time.perf_counter_ns()
        result = func(*args)
        end = time.perf_counter_ns()
    finally:
        if gc_was_on:
            gc.enable()
    return result, end - start


def load_into(store, records):
    for record in records:
        store.insert(record)


def format_record(record):
    return " | ".join("N/A" if v is None else str(v) for v in record.values())


def print_all(store, destination, header):
    print(header, file=destination)
    for record in store:
        print(format_record(record), file=destination)
    destination.flush()


def traverse_only(store):
    count = 0
    for _ in store:
        count += 1
    return count


def short(record, width=90):
    text = format_record(record)
    return text if len(text) <= width else text[:width - 3] + "..."


class Report:
    """Prints a line and also keeps it so the whole run can be saved to a file."""

    def __init__(self):
        self.lines = []

    def __call__(self, text=""):
        print(text)
        self.lines.append(text)

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.lines) + "\n")


def draw_table(out, title, headers, rows, footer=None):
    all_rows = rows + ([footer] if footer else [])
    widths = [max(len(str(h)), *(len(str(r[i])) for r in all_rows))
              for i, h in enumerate(headers)]
    line = "+-" + "-+-".join("-" * w for w in widths) + "-+"

    def fmt(cells):
        parts = [str(c).ljust(w) if i == 0 else str(c).rjust(w)
                 for i, (c, w) in enumerate(zip(cells, widths))]
        return "| " + " | ".join(parts) + " |"

    out()
    out(title)
    out(line)
    out(fmt(headers))
    out(line)
    for r in rows:
        out(fmt(r))
    if footer:
        out(line)
        out(fmt(footer))
    out(line)


def us(ns):
    return f"{ns / 1_000:,.2f}"       # nanoseconds -> microseconds text


def ms(ns):
    return f"{ns / 1_000_000:,.2f}"   # nanoseconds -> milliseconds text


def averages(rows, first_time_col):
    """Footer row with the average of every timing column."""
    count = len(rows)
    footer = ["Average"] + [""] * (first_time_col - 1)
    for col in range(first_time_col, len(rows[0])):
        values = [float(str(r[col]).replace(",", "")) for r in rows]
        footer.append(f"{sum(values) / count:,.2f}")
    return footer


def make_random_employee(rng, records, columns, used_ids):
    """A new employee with an unused random ID; every other field is taken
    from a randomly chosen existing employee, so all values are realistic."""
    biggest = max(used_ids)
    while True:
        new_id = rng.randint(1, 2 * biggest)
        if new_id not in used_ids:
            break
    new = {}
    for col in columns:
        new[col] = new_id if col == KEY else rng.choice(records)[col]
    return new


def warm_up(structures, rng, records, columns, rounds=10):
    """Untimed practice calls of find / insert / delete on every structure.

    Python 3.11+ speeds a function up after its first few calls (the
    "adaptive interpreter"), so the very first call of anything is several
    times slower than later ones. Without this, whichever trial runs first
    would be inflated for reasons that have nothing to do with the data
    structure. Each round inserts a dummy employee and deletes it again, so
    the structures end up exactly as they started.
    """
    dct = next(s for s in structures if isinstance(s, DictStore))
    ids = list(dct.table)
    for _ in range(rounds):
        dummy = make_random_employee(rng, records, columns, dct.table.keys())
        probe = rng.choice(ids)
        for s in structures:
            s.find(probe)
            s.insert(dummy)
            s.find(dummy[KEY])
            s.delete(dummy[KEY])


def check_same_size(structures):
    sizes = {s.name: len(s) for s in structures}
    if len(set(sizes.values())) != 1:
        raise RuntimeError(f"Structures disagree on size: {sizes}")
    return next(iter(sizes.values()))


# =============================================================================
# 4. THE EXPERIMENT
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="CMPSC 412 Lab 8")
    parser.add_argument("dataset", nargs="?", help="EMPLOYEE.arff / .csv / .pq")
    parser.add_argument("--screen", action="store_true",
                        help="print the records for Table-1 to the terminal")
    parser.add_argument("--seed", type=int, help="random seed (to repeat a run)")
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--rows", type=int, help="only use the first N rows")
    parser.add_argument("--outdir", default="lab8_output")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")     # never crash on odd characters
    os.makedirs(args.outdir, exist_ok=True)

    seed = args.seed if args.seed is not None else random.randrange(1_000_000)
    rng = random.Random(seed)
    out = Report()

    # ---------------------------------------------------------------- load --
    path = find_dataset(args.dataset)
    records, skipped = load_dataset(path)
    if args.rows:
        records = records[:args.rows]
    columns = list(records[0].keys())
    n = len(records)
    ids_in_file_order = [r[KEY] for r in records]
    file_sorted = all(a < b for a, b in zip(ids_in_file_order, ids_in_file_order[1:]))

    out("=" * 78)
    out("CMPSC 412 - Lab 8: Which data structure works better?")
    out("=" * 78)
    out(f"Dataset file     : {os.path.basename(path)}")
    out(f"Employees loaded : {n:,}   ({len(columns)} columns, {skipped} rows skipped)")
    out(f"Employee_ID range: {min(ids_in_file_order):,} .. {max(ids_in_file_order):,}")
    out(f"File sorted by ID: {'yes' if file_sorted else 'no'}")
    out(f"Python           : {sys.version.split()[0]}")
    out(f"Random seed      : {seed}   (run with --seed {seed} to repeat these choices)")

    # --------------------------------------------------------------- build --
    structures = [ListStore(), DictStore(), BSTStore(), LinkedListStore()]
    lst, dct, bst, linked = structures

    # The BST gets the records in shuffled order. Inserting IDs in sorted
    # order would turn the tree into one long right-leaning chain (height = n),
    # i.e. a slow linked list. Random order keeps the height around 2-3 x log2(n).
    bst_order = records[:]
    rng.shuffle(bst_order)

    build_rows = []
    for s in structures:
        order = bst_order if s is bst else records
        _, ns = time_call(load_into, s, order)
        build_rows.append([s.name, ms(ns)])
    check_same_size(structures)

    out(f"BST height       : {bst.height()} levels "
        f"(a perfectly balanced tree would need {math.ceil(math.log2(n + 1))})")
    draw_table(out, "Extra (not required) - time to build each structure from the data",
               ["Structure", "Build time (ms)"], build_rows)

    # ------------------------------------------------- Table-1: print all --
    out()
    out("-" * 78)
    out("1. PRINT ALL ELEMENTS")
    out("-" * 78)
    where = "the terminal" if args.screen else f"text files in {args.outdir}/"
    out(f"Every record of every structure is printed to {where}.")
    header = " | ".join(columns)
    t1_rows = []
    for s in structures:
        if args.screen:
            _, print_ns = time_call(print_all, s, sys.stdout, header)
            target = "screen"
        else:
            target = os.path.join(args.outdir, f"print_{s.name.lower().replace(' ', '_')}.txt")
            with open(target, "w", encoding="utf-8") as f:
                _, print_ns = time_call(print_all, s, f, header)
        count, walk_ns = time_call(traverse_only, s)
        t1_rows.append([s.name, f"{count:,}", ms(print_ns), ms(walk_ns)])
        out()
        out(f"{s.name}: printed {count:,} records in {ms(print_ns)} ms -> {target}")
        out("   first 3 printed lines:")
        for record in itertools.islice(s, 3):
            out("   " + short(record))
    draw_table(out, "Table-1: Time to print all elements",
               ["Structure", "Records", "Print all (ms)", "Traverse only, no printing (ms)"],
               t1_rows)

    # ---------------------------------------------------- Table-2: find ----
    out()
    out("-" * 78)
    out("2. FIND (RETRIEVE) A RANDOM EMPLOYEE_ID")
    out("-" * 78)
    warm_up(structures, rng, records, columns)
    check_same_size(structures)
    out("(10 untimed warm-up rounds of find/insert/delete were run first.)")
    t2_rows = []
    for trial in range(1, args.trials + 1):
        emp_id = rng.choice(list(dct.table))           # an ID that exists
        pos, depth = lst.position(emp_id), bst.depth(emp_id)
        out()
        out(f"Trial {trial}: find Employee_ID {emp_id}  "
            f"(position {pos:,} of {len(lst):,} in the list/linked list; BST depth {depth})")
        row = [trial, emp_id, f"{pos:,}", depth]
        for s in structures:
            found, ns = time_call(s.find, emp_id)
            if found is None or found[KEY] != emp_id:
                raise RuntimeError(f"{s.name} failed to find {emp_id}")
            row.append(us(ns))
            out(f"   {s.name:<12} {us(ns):>12} µs   found: {short(found, 60)}")
        t2_rows.append(row)
    headers = ["Trial", "Employee_ID", "List position", "BST depth"] + \
              [f"{s.name} (µs)" for s in structures]
    draw_table(out, "Table-2: Time to find a random Employee_ID",
               headers, t2_rows, averages(t2_rows, 4))

    # -------------------------------------------------- Table-3: insert ----
    out()
    out("-" * 78)
    out("3. INSERT A RANDOM NEW EMPLOYEE")
    out("-" * 78)
    t3_rows = []
    for trial in range(1, args.trials + 1):
        new = make_random_employee(rng, records, columns, dct.table.keys())
        out()
        out(f"Trial {trial}: insert {short(new, 70)}")
        row = [trial, new[KEY]]
        times = []
        for s in structures:
            _, ns = time_call(s.insert, new)
            times.append(ns)
            out(f"   {s.name:<12} {us(ns):>12} µs")
        for s in structures:                            # verify (not timed)
            if s.find(new[KEY]) is not new:
                raise RuntimeError(f"{s.name} lost the inserted record")
        size = check_same_size(structures)
        depth = bst.depth(new[KEY])
        out(f"   all four now hold {size:,} records; new node is at BST depth {depth}")
        t3_rows.append(row + [depth] + [us(t) for t in times])
    headers = ["Trial", "New Employee_ID", "BST depth"] + \
              [f"{s.name} (µs)" for s in structures]
    draw_table(out, "Table-3: Time to insert a random new employee",
               headers, t3_rows, averages(t3_rows, 3))

    # -------------------------------------------------- Table-4: delete ----
    out()
    out("-" * 78)
    out("4. DELETE A RANDOM EMPLOYEE_ID")
    out("-" * 78)
    t4_rows = []
    for trial in range(1, args.trials + 1):
        emp_id = rng.choice(list(dct.table))
        pos, depth = lst.position(emp_id), bst.depth(emp_id)
        out()
        out(f"Trial {trial}: delete Employee_ID {emp_id}  "
            f"(position {pos:,} of {len(lst):,}; BST depth {depth})")
        row = [trial, emp_id, f"{pos:,}", depth]
        for s in structures:
            ok, ns = time_call(s.delete, emp_id)
            if not ok:
                raise RuntimeError(f"{s.name} could not delete {emp_id}")
            row.append(us(ns))
            out(f"   {s.name:<12} {us(ns):>12} µs")
        for s in structures:                            # verify (not timed)
            if s.find(emp_id) is not None:
                raise RuntimeError(f"{s.name} still contains {emp_id}")
        size = check_same_size(structures)
        out(f"   all four now hold {size:,} records")
        t4_rows.append(row)
    headers = ["Trial", "Employee_ID", "List position", "BST depth"] + \
              [f"{s.name} (µs)" for s in structures]
    draw_table(out, "Table-4: Time to delete a random Employee_ID",
               headers, t4_rows, averages(t4_rows, 4))

    # ------------------------------------------------------------ summary --
    t2_avg = averages(t2_rows, 4)[4:]
    t3_avg = averages(t3_rows, 3)[3:]
    t4_avg = averages(t4_rows, 4)[4:]
    summary = [[s.name, t1_rows[i][2], t2_avg[i], t3_avg[i], t4_avg[i]]
               for i, s in enumerate(structures)]
    draw_table(out, "Summary of averages",
               ["Structure", "Print all (ms)", "Find (µs)", "Insert (µs)", "Delete (µs)"],
               summary)

    results_path = os.path.join(args.outdir, "lab8_results.txt")
    out()
    out(f"Results saved to {results_path}")
    out.save(results_path)


if __name__ == "__main__":
    main()