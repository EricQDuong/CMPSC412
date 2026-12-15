"""
CMPSC 412 - Lab 9: Develop your own Data Structure
Author: Eric Duong

TriageQ: an Emergency Room patient priority system.

TriageQ is one data structure, an "indexed priority queue", built from two parts:
  1. A max-heap stored in a Python list. It decides WHO IS NEXT: the most
     critical patient is always at index 0.
  2. A Python dictionary (hash map) from patient ID to that patient's index in
     the heap list. It remembers WHERE EVERY PATIENT IS, so any patient can be
     found, updated or removed without searching the heap.

Severity runs from 1 (minor) to 10 (most critical). Patients with the same
severity are seen in the order they arrived.

Running this file runs every test case, then offers an interactive ER menu.
"""

import random
import time


# ---------------------------------------------------------------------------
# The patient record stored in each heap slot
# ---------------------------------------------------------------------------
class Patient:
    def __init__(self, patient_id, name, severity, arrival):
        self.patient_id = patient_id  # unique key used by the dictionary
        self.name = name
        self.severity = severity      # 1 (minor) to 10 (most critical)
        self.arrival = arrival        # check-in number, breaks ties fairly

    def __str__(self):
        return f"{self.name} (severity {self.severity})"


# ---------------------------------------------------------------------------
# TriageQ: max-heap + dictionary working as one data structure
# ---------------------------------------------------------------------------
class TriageQ:
    MIN_SEVERITY = 1
    MAX_SEVERITY = 10

    def __init__(self):
        self._heap = []       # max-heap of Patient records, stored in a list
        self._pos = {}        # dictionary: patient ID -> index in self._heap
        self._arrivals = 0    # counts check-ins, used to break ties
        self.last_swaps = 0   # sift swaps made by the most recent operation

    # ----- basic information -------------------------------------------------
    def __len__(self):
        return len(self._heap)

    def __contains__(self, patient_id):
        return patient_id in self._pos

    def is_empty(self):
        return len(self._heap) == 0

    # ----- dictionary helpers (the "where is this patient?" part) -------------
    def _is_duplicate(self, patient_id):
        return patient_id in self._pos                    # O(1)

    def _index_of(self, patient_id):
        if patient_id not in self._pos:
            raise KeyError(f"No waiting patient with ID {patient_id!r}")
        return self._pos[patient_id]                      # O(1)

    def _record(self, index):
        """Store the current index of the patient sitting at heap[index]."""
        self._pos[self._heap[index].patient_id] = index

    def _forget(self, patient_id):
        del self._pos[patient_id]

    # ----- heap helpers (the "who is next?" part) -----------------------------
    @staticmethod
    def _outranks(a, b):
        """True if patient a should be seen before patient b."""
        if a.severity != b.severity:
            return a.severity > b.severity
        return a.arrival < b.arrival

    def _swap(self, i, j):
        """Swap two heap slots AND update both dictionary entries.

        Every move inside the heap goes through this one method, so the
        dictionary can never fall out of sync with the heap.
        """
        self._heap[i], self._heap[j] = self._heap[j], self._heap[i]
        self._record(i)
        self._record(j)

    def _sift_up(self, i):
        while i > 0:
            parent = (i - 1) // 2
            if self._outranks(self._heap[i], self._heap[parent]):
                self._swap(i, parent)
                self.last_swaps += 1
                i = parent
            else:
                break

    def _sift_down(self, i):
        n = len(self._heap)
        while True:
            left, right = 2 * i + 1, 2 * i + 2
            best = i
            if left < n and self._outranks(self._heap[left], self._heap[best]):
                best = left
            if right < n and self._outranks(self._heap[right], self._heap[best]):
                best = right
            if best == i:
                break
            self._swap(i, best)
            self.last_swaps += 1
            i = best

    @classmethod
    def _check_severity(cls, severity):
        if isinstance(severity, bool) or not isinstance(severity, int):
            raise ValueError(f"Severity must be a whole number, got {severity!r}")
        if not cls.MIN_SEVERITY <= severity <= cls.MAX_SEVERITY:
            raise ValueError(f"Severity must be between 1 and 10, got {severity}")

    # ----- public operations --------------------------------------------------
    def admit(self, patient_id, name, severity):
        """Check a patient in. O(log n)."""
        self._check_severity(severity)
        if self._is_duplicate(patient_id):
            raise ValueError(f"Patient ID {patient_id!r} is already waiting")
        self._arrivals += 1
        patient = Patient(patient_id, name, severity, self._arrivals)
        self._heap.append(patient)
        self._record(len(self._heap) - 1)
        self.last_swaps = 0
        self._sift_up(len(self._heap) - 1)
        return patient

    def peek(self):
        """Return the next patient without removing them. O(1)."""
        return self._heap[0] if self._heap else None

    def next_patient(self):
        """Remove and return the most critical patient. O(log n)."""
        if not self._heap:
            raise IndexError("No patients are waiting")
        top = self._heap[0]
        self._swap(0, len(self._heap) - 1)
        self._heap.pop()
        self._forget(top.patient_id)
        self.last_swaps = 0
        if self._heap:
            self._sift_down(0)
        return top

    def update_severity(self, patient_id, new_severity):
        """Change a patient's severity and move them. O(log n). Returns the old severity."""
        self._check_severity(new_severity)
        i = self._index_of(patient_id)          # dictionary: O(1), no search
        patient = self._heap[i]
        old = patient.severity
        patient.severity = new_severity
        self.last_swaps = 0
        if new_severity > old:
            self._sift_up(i)                     # got worse: move toward the front
        elif new_severity < old:
            self._sift_down(i)                   # improved: move toward the back
        return old

    def remove(self, patient_id):
        """Remove a patient who leaves before being seen. O(log n)."""
        i = self._index_of(patient_id)
        patient = self._heap[i]
        self._swap(i, len(self._heap) - 1)
        self._heap.pop()
        self._forget(patient_id)
        self.last_swaps = 0
        if i < len(self._heap):                  # nothing to fix if it was the last slot
            self._sift_up(i)
            self._sift_down(i)
        return patient

    def find(self, patient_id):
        """Return a waiting patient's record. O(1)."""
        return self._heap[self._index_of(patient_id)]

    def position(self, patient_id):
        """Return a waiting patient's index in the heap list. O(1)."""
        return self._index_of(patient_id)

    # ----- views used by the tests and the menu -------------------------------
    def heap_list(self):
        return [f"{p.name} {p.severity}" for p in self._heap]

    def dictionary(self):
        return dict(sorted(self._pos.items()))

    def levels(self):
        """Split the heap list into tree levels: 1 patient, then 2, then 4, ..."""
        rows, start, width = [], 0, 1
        while start < len(self._heap):
            rows.append(self.heap_list()[start:start + width])
            start, width = start + width, width * 2
        return rows

    def is_valid(self):
        """Check both rules: the heap property, and the dictionary matches the heap."""
        for i in range(1, len(self._heap)):
            if self._outranks(self._heap[i], self._heap[(i - 1) // 2]):
                return False
        if len(self._pos) != len(self._heap):
            return False
        return all(self._pos.get(p.patient_id) == i for i, p in enumerate(self._heap))


# ---------------------------------------------------------------------------
# Baseline for the timing test: the same heap WITHOUT the dictionary
# ---------------------------------------------------------------------------
class PlainHeap(TriageQ):
    """A plain max-heap. It has no dictionary, so finding a patient means
    scanning the whole heap list: O(n). Used only for the timing comparison."""

    def __contains__(self, patient_id):
        return any(p.patient_id == patient_id for p in self._heap)

    def _is_duplicate(self, patient_id):
        return False   # no fast way to check; the timing test uses unique IDs

    def _index_of(self, patient_id):
        for i, p in enumerate(self._heap):       # linear search: O(n)
            if p.patient_id == patient_id:
                return i
        raise KeyError(f"No waiting patient with ID {patient_id!r}")

    def _record(self, index):
        pass           # nothing to keep in sync

    def _forget(self, patient_id):
        pass


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------
RESULTS = {"passed": 0, "failed": 0}
EXAMPLE_PATIENTS = [("Ana", 7), ("Ben", 4), ("Cara", 9), ("Dev", 5), ("Eli", 3)]


def header(title):
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)


def check(description, condition):
    if condition:
        RESULTS["passed"] += 1
        print(f"  [PASS] {description}")
    else:
        RESULTS["failed"] += 1
        print(f"  [FAIL] {description}")


def check_raises(description, error_type, func, *args):
    try:
        func(*args)
    except error_type as error:
        check(description, True)
        print(f"         {error_type.__name__}: {error.args[0]}")
        return
    except Exception as error:  # wrong kind of error
        check(f"{description} (raised {type(error).__name__} instead)", False)
        return
    check(f"{description} (no error was raised)", False)


def show(q, title=None):
    if title:
        print(f"  {title}")
    print(f"    Heap list  : [{', '.join(q.heap_list())}]")
    print(f"    Dictionary : {q.dictionary()}")


def show_tree(q):
    print("    Heap drawn as a tree:")
    for depth, row in enumerate(q.levels()):
        print(f"      level {depth}: " + "   ".join(row))


def build_example_queue():
    """The five patients used in the report's examples.
    IDs are first names so the dictionary is easy to read; a real ER would
    use wristband numbers."""
    q = TriageQ()
    for name, severity in EXAMPLE_PATIENTS:
        q.admit(name, name, severity)
    return q


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------
def test_1_check_in():
    header("TEST 1: Checking patients in (admit + sift-up)")
    q = TriageQ()
    for name, severity in EXAMPLE_PATIENTS:
        q.admit(name, name, severity)
        print(f"  Admit {name:<4} severity {severity:>2}  ->  {q.last_swaps} swap(s)   "
              f"heap: [{', '.join(q.heap_list())}]")
    print()
    show_tree(q)
    print(f"    Dictionary : {q.dictionary()}")
    print()
    check("Heap list is [Cara 9, Dev 5, Ana 7, Ben 4, Eli 3]",
          q.heap_list() == ["Cara 9", "Dev 5", "Ana 7", "Ben 4", "Eli 3"])
    check("Dictionary holds every patient's index",
          q.dictionary() == {"Ana": 2, "Ben": 3, "Cara": 0, "Dev": 1, "Eli": 4})
    check("Most critical patient (Cara, 9) is at the front", q.peek().name == "Cara")
    check("Heap rule and dictionary are both correct", q.is_valid())


def test_2_find():
    header("TEST 2: Finding a patient by ID (dictionary lookup)")
    q = build_example_queue()
    show(q, "Waiting room:")
    index = q.position("Ben")
    patient = q.find("Ben")
    print(f"  Dictionary lookup  pos['Ben']  ->  {index}")
    print(f"  Heap list slot     heap[{index}]     ->  {patient}")
    print()
    check("Ben is found at index 3 without searching the heap", index == 3)
    check("The record at that index is Ben with severity 4",
          patient.name == "Ben" and patient.severity == 4)
    check("'Ben' in queue is True and 'Zed' in queue is False",
          "Ben" in q and "Zed" not in q)
    check_raises("Looking up an unknown ID is reported clearly", KeyError, q.find, "Zed")


def test_3_patient_gets_worse():
    header("TEST 3: A patient gets worse (update_severity + sift-up)")
    q = build_example_queue()
    show(q, "Before:")
    old = q.update_severity("Ben", 10)
    print(f"  update_severity('Ben', 10): severity {old} -> 10, {q.last_swaps} swap(s)")
    show(q, "After:")
    show_tree(q)
    print()
    check("Ben moved from index 3 to the front in 2 swaps", q.last_swaps == 2)
    check("Heap list is [Ben 10, Cara 9, Ana 7, Dev 5, Eli 3]",
          q.heap_list() == ["Ben 10", "Cara 9", "Ana 7", "Dev 5", "Eli 3"])
    check("Dictionary updated: Ben -> 0, Cara -> 1, Dev -> 3",
          q.position("Ben") == 0 and q.position("Cara") == 1 and q.position("Dev") == 3)
    check("Ben is now the next patient", q.peek().name == "Ben")
    check("Heap rule and dictionary are both correct", q.is_valid())


def test_4_next_patient():
    header("TEST 4: Calling the next patient (next_patient + sift-down)")
    q = build_example_queue()
    q.update_severity("Ben", 10)
    show(q, "Before (the end of Test 3):")
    seen = q.next_patient()
    print(f"  next_patient() -> {seen}, then {q.last_swaps} swap(s) to restore the heap")
    show(q, "After:")
    print()
    check("Ben is the patient called", seen.name == "Ben")
    check("Heap list is [Cara 9, Dev 5, Ana 7, Eli 3]",
          q.heap_list() == ["Cara 9", "Dev 5", "Ana 7", "Eli 3"])
    check("Ben's dictionary entry was deleted", "Ben" not in q)
    check("Dictionary updated: Cara -> 0, Dev -> 1, Eli -> 3",
          q.dictionary() == {"Ana": 2, "Cara": 0, "Dev": 1, "Eli": 3})
    check("Heap rule and dictionary are both correct", q.is_valid())


def test_5_patient_improves():
    header("TEST 5: A patient improves (update_severity + sift-down)")
    q = build_example_queue()
    q.update_severity("Ben", 10)
    q.next_patient()
    show(q, "Before (the end of Test 4):")
    old = q.update_severity("Cara", 2)
    print(f"  update_severity('Cara', 2): severity {old} -> 2, {q.last_swaps} swap(s)")
    show(q, "After:")
    print()
    check("Cara moved down and Ana (7) is now next", q.peek().name == "Ana")
    check("Heap list is [Ana 7, Dev 5, Cara 2, Eli 3]",
          q.heap_list() == ["Ana 7", "Dev 5", "Cara 2", "Eli 3"])
    check("Heap rule and dictionary are both correct", q.is_valid())


def test_6_patient_leaves():
    header("TEST 6: Patients leave before being seen (remove)")
    q = build_example_queue()
    q.update_severity("Ben", 10)
    q.next_patient()
    q.update_severity("Cara", 2)
    show(q, "Before (the end of Test 5):")
    left = q.remove("Dev")
    print(f"  remove('Dev')  -> {left} removed from the middle of the heap")
    show(q)
    check("Dev is gone and the other three remain",
          "Dev" not in q and q.heap_list() == ["Ana 7", "Eli 3", "Cara 2"])
    check("Heap rule and dictionary are both correct", q.is_valid())
    left = q.remove("Cara")
    print(f"  remove('Cara') -> {left} removed from the last slot (edge case)")
    show(q)
    check("Removing the last slot needs no sifting",
          q.heap_list() == ["Ana 7", "Eli 3"] and q.last_swaps == 0)
    check("Heap rule and dictionary are both correct", q.is_valid())


def test_7_ties():
    header("TEST 7: Equal severities are seen first-come, first-served")
    q = TriageQ()
    for name, severity in [("Fay", 6), ("Gus", 6), ("Hal", 6), ("Ivy", 8)]:
        q.admit(name, name, severity)
        print(f"  Admit {name} severity {severity}")
    order = [q.next_patient().name for _ in range(len(q))]
    print(f"  Order called: {', '.join(order)}")
    print()
    check("Ivy (8) first, then Fay, Gus, Hal in arrival order",
          order == ["Ivy", "Fay", "Gus", "Hal"])
    check("Queue is empty afterwards", q.is_empty() and q.dictionary() == {})


def test_8_errors():
    header("TEST 8: Bad input is rejected without breaking the queue")
    q = build_example_queue()
    check_raises("A second patient with ID 'Ben' is rejected", ValueError, q.admit, "Ben", "Ben", 5)
    check_raises("Severity 0 is rejected", ValueError, q.admit, "Zed", "Zed", 0)
    check_raises("Severity 11 is rejected", ValueError, q.update_severity, "Ana", 11)
    check_raises("Severity 'high' is rejected", ValueError, q.admit, "Zed", "Zed", "high")
    check_raises("Updating an unknown ID is rejected", KeyError, q.update_severity, "Zed", 5)
    check_raises("Removing an unknown ID is rejected", KeyError, q.remove, "Zed")
    check("After all the rejected calls, the queue is unchanged",
          q.heap_list() == ["Cara 9", "Dev 5", "Ana 7", "Ben 4", "Eli 3"] and q.is_valid())
    empty = TriageQ()
    check_raises("Calling next_patient on an empty queue is rejected",
                 IndexError, empty.next_patient)
    check("peek() on an empty queue returns None", empty.peek() is None)


def test_9_random_stress(operations=3000, seed=412):
    header(f"TEST 9: Random stress test ({operations:,} mixed operations)")
    rng = random.Random(seed)
    q = TriageQ()
    expected = {}            # patient ID -> [severity, arrival], kept separately
    counts = {"admit": 0, "update": 0, "remove": 0, "next": 0}
    always_valid = True
    next_correct = True
    next_id = 0
    for _ in range(operations):
        action = "admit" if not expected else rng.choices(
            ["admit", "update", "remove", "next"], weights=[40, 25, 15, 20])[0]
        if action == "admit":
            pid = f"P{next_id}"
            next_id += 1
            patient = q.admit(pid, pid, rng.randint(1, 10))
            expected[pid] = [patient.severity, patient.arrival]
        elif action == "update":
            pid = rng.choice(list(expected))
            new = rng.randint(1, 10)
            q.update_severity(pid, new)
            expected[pid][0] = new
        elif action == "remove":
            pid = rng.choice(list(expected))
            q.remove(pid)
            del expected[pid]
        else:
            should_be = max(expected, key=lambda k: (expected[k][0], -expected[k][1]))
            seen = q.next_patient()
            next_correct = next_correct and seen.patient_id == should_be
            del expected[seen.patient_id]
        counts[action] += 1
        always_valid = always_valid and q.is_valid() and len(q) == len(expected)
    print(f"  Operations run: {counts['admit']} admit, {counts['update']} update, "
          f"{counts['remove']} remove, {counts['next']} next_patient")
    print(f"  Patients still waiting at the end: {len(q)}")
    print()
    check("Heap rule and dictionary were correct after every operation", always_valid)
    check("Every next_patient() returned the most critical patient", next_correct)


def time_updates(queue_class, n, updates, seed):
    rng = random.Random(seed)
    q = queue_class()
    for k in range(n):
        q.admit(f"P{k}", f"Patient {k}", rng.randint(1, 10))
    targets = [f"P{rng.randrange(n)}" for _ in range(updates)]
    severities = [rng.randint(1, 10) for _ in range(updates)]
    start = time.perf_counter()
    for pid, severity in zip(targets, severities):
        q.update_severity(pid, severity)
    elapsed_ms = (time.perf_counter() - start) * 1000
    return elapsed_ms, q.peek().patient_id


def test_10_timing(sizes=(10_000, 20_000, 40_000), updates=1_000):
    header(f"TEST 10: Timing {updates:,} severity updates, plain heap vs TriageQ")
    print(f"  {'Patients waiting':>16} | {'Plain heap (ms)':>15} | {'TriageQ (ms)':>12} | {'Speed-up':>8}")
    print(f"  {'-' * 16}-+-{'-' * 15}-+-{'-' * 12}-+-{'-' * 8}")
    always_faster = True
    same_answer = True
    for n in sizes:
        plain_ms, plain_next = time_updates(PlainHeap, n, updates, seed=n)
        triage_ms, triage_next = time_updates(TriageQ, n, updates, seed=n)
        always_faster = always_faster and triage_ms < plain_ms
        same_answer = same_answer and plain_next == triage_next
        print(f"  {n:>16,} | {plain_ms:>15.1f} | {triage_ms:>12.1f} | {plain_ms / triage_ms:>7.0f}x")
    print()
    print("  The plain heap must search the list for each patient (O(n)), so its time")
    print("  grows with the waiting room. TriageQ jumps straight to the patient through")
    print("  the dictionary (O(1)) and sifts in O(log n), so it stays far faster.")
    print()
    check("Both versions agree on who is next after the updates", same_answer)
    check("TriageQ is faster at every size", always_faster)


def run_all_tests():
    test_1_check_in()
    test_2_find()
    test_3_patient_gets_worse()
    test_4_next_patient()
    test_5_patient_improves()
    test_6_patient_leaves()
    test_7_ties()
    test_8_errors()
    test_9_random_stress()
    test_10_timing()
    header("SUMMARY")
    total = RESULTS["passed"] + RESULTS["failed"]
    print(f"  {RESULTS['passed']} of {total} checks passed, {RESULTS['failed']} failed")


# ---------------------------------------------------------------------------
# Interactive menu for the in-class demonstration
# ---------------------------------------------------------------------------
def read_severity(prompt):
    text = input(prompt).strip()
    if not text.lstrip("-").isdigit():
        raise ValueError(f"Severity must be a whole number, got {text!r}")
    return int(text)


def interactive_menu():
    q = TriageQ()
    menu = """
------------------- TriageQ ER menu -------------------
 1. Check in a patient          5. Find a patient
 2. Call the next patient       6. Show the waiting room
 3. Update a patient's severity 7. Load the 5 example patients
 4. A patient leaves            0. Quit
-------------------------------------------------------"""
    while True:
        print(menu)
        choice = input("Choose an option: ").strip()
        try:
            if choice == "1":
                pid = input("  Patient ID: ").strip()
                name = input("  Name: ").strip()
                severity = read_severity("  Severity (1-10): ")
                q.admit(pid, name, severity)
                print(f"  Checked in {name} ({q.last_swaps} swap(s)).")
            elif choice == "2":
                print(f"  Now seeing: {q.next_patient()} ({q.last_swaps} swap(s) to restore the heap)")
            elif choice == "3":
                pid = input("  Patient ID: ").strip()
                severity = read_severity("  New severity (1-10): ")
                old = q.update_severity(pid, severity)
                print(f"  {pid}: severity {old} -> {severity} ({q.last_swaps} swap(s)).")
            elif choice == "4":
                pid = input("  Patient ID: ").strip()
                print(f"  {q.remove(pid)} has left.")
            elif choice == "5":
                pid = input("  Patient ID: ").strip()
                print(f"  {q.find(pid)} is at index {q.position(pid)} of the heap list.")
            elif choice == "6":
                if q.is_empty():
                    print("  No patients are waiting.")
                else:
                    show(q)
                    show_tree(q)
                    print(f"    Next patient: {q.peek()}")
            elif choice == "7":
                for name, severity in EXAMPLE_PATIENTS:
                    if name not in q:
                        q.admit(name, name, severity)
                print("  Loaded Ana 7, Ben 4, Cara 9, Dev 5 and Eli 3.")
            elif choice == "0":
                print("Goodbye.")
                break
            else:
                print("  Please choose a number from 0 to 7.")
        except (ValueError, KeyError, IndexError) as error:
            print(f"  Error: {error.args[0] if error.args else error}")


if __name__ == "__main__":
    run_all_tests()
    answer = input("\nStart the interactive ER menu? (y/n): ")
    if answer.strip().lower().startswith("y"):
        interactive_menu()
