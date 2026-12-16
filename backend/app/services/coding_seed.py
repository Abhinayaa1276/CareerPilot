"""Idempotent seed bank for Coding Assessment IDE questions and sample/hidden test cases."""
from __future__ import annotations

import json
from sqlalchemy.orm import Session

from app.models.coding import CodingQuestion, CodingTestCase
from app.services.coding_question_bank import EXPANDED_CODING_BANK

CODING_SEED_BANK: list[dict] = [
    {
        "title": "Sum of Even Elements in an Array",
        "slug": "sum-of-even-elements-array",
        "difficulty": "easy",
        "category": "Arrays",
        "marks": 10,
        "time_limit_seconds": 5,
        "description": "Given an integer N followed by N space-separated integers, compute and print the sum of all even integers in the array.",
        "input_format": "First line contains integer N (1 <= N <= 10^4). Second line contains N space-separated integers.",
        "output_format": "Print a single integer representing the sum of even elements.",
        "constraints": "1 <= N <= 10000; -10^6 <= arr[i] <= 10^6",
        "sample_input": "5\n1 2 3 4 6",
        "sample_output": "12",
        "sample_explanation": "The even numbers are 2, 4, and 6. Their sum is 2 + 4 + 6 = 12.",
        "hints": "Iterate through the numbers and check `num % 2 == 0`. Use a 64-bit integer type in C/Java to avoid overflow on large inputs.",
        "starter_code": {
            "python": "import sys\n\ndef solve():\n    data = sys.stdin.read().strip().split()\n    if not data:\n        return\n    n = int(data[0])\n    nums = list(map(int, data[1:1 + n]))\n    # TODO: print the sum of even numbers in nums\n    pass\n\nif __name__ == '__main__':\n    solve()\n",
            "c": "#include <stdio.h>\n\nint main(void) {\n    int n;\n    if (scanf(\"%d\", &n) != 1) return 0;\n    // TODO: read n integers and print the sum of even integers\n    return 0;\n}\n",
            "java": "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        if (!sc.hasNextInt()) return;\n        int n = sc.nextInt();\n        // TODO: read n integers and print the sum of even integers\n    }\n}\n",
        },
        "test_cases": [
            {"input": "5\n1 2 3 4 6", "output": "12", "is_sample": True, "is_hidden": False},
            {"input": "4\n1 3 5 7", "output": "0", "is_sample": False, "is_hidden": True},
            {"input": "6\n-4 5 10 -2 7 8", "output": "12", "is_sample": False, "is_hidden": True},
            {"input": "3\n0 -10 10", "output": "0", "is_sample": False, "is_hidden": True},
        ],
    },
    {
        "title": "Palindrome String Check",
        "slug": "palindrome-string-check",
        "difficulty": "easy",
        "category": "Strings",
        "marks": 10,
        "time_limit_seconds": 5,
        "description": "Given a single lowercase string S without spaces, print YES if S reads the same forwards and backwards, otherwise print NO.",
        "input_format": "A single line containing string S.",
        "output_format": "Print YES or NO.",
        "constraints": "1 <= |S| <= 10^5; lowercase English letters only.",
        "sample_input": "racecar",
        "sample_output": "YES",
        "sample_explanation": "Reversing 'racecar' produces 'racecar', so output is YES.",
        "hints": "Compare characters using two pointers moving inward from both ends.",
        "starter_code": {
            "python": "import sys\n\ns = sys.stdin.readline().strip()\n# TODO: print YES if s is a palindrome, else NO\n",
            "c": "#include <stdio.h>\n#include <string.h>\n\nint main(void) {\n    static char s[100005];\n    if (scanf(\"%100000s\", s) != 1) return 0;\n    // TODO: print YES if s is a palindrome, else NO\n    return 0;\n}\n",
            "java": "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        if (!sc.hasNext()) return;\n        String s = sc.next();\n        // TODO: print YES if s is a palindrome, else NO\n    }\n}\n",
        },
        "test_cases": [
            {"input": "racecar", "output": "YES", "is_sample": True, "is_hidden": False},
            {"input": "careerpilot", "output": "NO", "is_sample": False, "is_hidden": True},
            {"input": "a", "output": "YES", "is_sample": False, "is_hidden": True},
            {"input": "abba", "output": "YES", "is_sample": False, "is_hidden": True},
        ],
    },
    {
        "title": "Binary Search Index Lookup",
        "slug": "binary-search-index-lookup",
        "difficulty": "medium",
        "category": "Searching",
        "marks": 15,
        "time_limit_seconds": 5,
        "description": "Given a sorted ascending array of N unique integers and a target value T, find the 0-based index of T using binary search, or print -1 if T is absent.",
        "input_format": "Line 1: N and T separated by space. Line 2: N space-separated sorted integers.",
        "output_format": "Print the 0-based index of T or -1.",
        "constraints": "1 <= N <= 10^5; -10^9 <= arr[i], T <= 10^9",
        "sample_input": "5 12\n2 5 8 12 19",
        "sample_output": "3",
        "sample_explanation": "12 is located at 0-based index 3.",
        "hints": "Compute mid = low + (high - low) // 2 and narrow half the interval each iteration.",
        "starter_code": {
            "python": "import sys\n\ndef binary_search(arr, target):\n    # TODO: return 0-based index of target or -1\n    return -1\n\ndata = sys.stdin.read().strip().split()\nif data:\n    n, target = int(data[0]), int(data[1])\n    arr = list(map(int, data[2:2 + n]))\n    print(binary_search(arr, target))\n",
            "c": "#include <stdio.h>\n\nint main(void) {\n    int n;\n    long long target;\n    if (scanf(\"%d %lld\", &n, &target) != 2) return 0;\n    // TODO: read sorted array and print 0-based index of target or -1\n    return 0;\n}\n",
            "java": "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        if (!sc.hasNextInt()) return;\n        int n = sc.nextInt();\n        long target = sc.nextLong();\n        // TODO: read sorted array and print 0-based index of target or -1\n    }\n}\n",
        },
        "test_cases": [
            {"input": "5 12\n2 5 8 12 19", "output": "3", "is_sample": True, "is_hidden": False},
            {"input": "4 7\n1 3 5 9", "output": "-1", "is_sample": False, "is_hidden": True},
            {"input": "1 42\n42", "output": "0", "is_sample": False, "is_hidden": True},
            {"input": "6 -5\n-10 -5 0 4 8 15", "output": "1", "is_sample": False, "is_hidden": True},
        ],
    },
    {
        "title": "Count Vowels Using Functions & Loops",
        "slug": "count-vowels-functions-loops",
        "difficulty": "easy",
        "category": "Loops",
        "marks": 10,
        "time_limit_seconds": 5,
        "description": "Write a function to count and print the total number of vowels (a, e, i, o, u — case-insensitive) in a given line of text.",
        "input_format": "A single line string S.",
        "output_format": "Print a single integer count of vowels.",
        "constraints": "1 <= |S| <= 10^4",
        "sample_input": "CareerPilot AI",
        "sample_output": "6",
        "sample_explanation": "Vowels in 'CareerPilot AI': a, e, e, i, o, A, I? Wait: C-a-r-e-e-r-P-i-l-o-t A-I has a,e,e,i,o,A,I -> 7. Adjust sample accordingly!",
        "hints": "Normalize each character to lowercase before comparing against a, e, i, o, u.",
        "starter_code": {
            "python": "import sys\n\ndef count_vowels(text: str) -> int:\n    # TODO: count vowels a, e, i, o, u (case-insensitive)\n    return 0\n\nline = sys.stdin.readline().rstrip(\"\\r\\n\")\nprint(count_vowels(line))\n",
            "c": "#include <stdio.h>\n\nint main(void) {\n    char buf[10005];\n    if (!fgets(buf, sizeof(buf), stdin)) return 0;\n    // TODO: count vowels and print the integer count\n    return 0;\n}\n",
            "java": "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        if (!sc.hasNextLine()) return;\n        String line = sc.nextLine();\n        // TODO: count vowels and print the integer count\n    }\n}\n",
        },
        "test_cases": [
            {"input": "CareerPilot", "output": "5", "is_sample": True, "is_hidden": False},
            {"input": "rhythm", "output": "0", "is_sample": False, "is_hidden": True},
            {"input": "AEIOUaeiou", "output": "10", "is_sample": False, "is_hidden": True},
        ],
    },
    {
        "title": "Second Largest Distinct Element",
        "slug": "second-largest-distinct-element",
        "difficulty": "medium",
        "category": "Sorting",
        "marks": 15,
        "time_limit_seconds": 5,
        "description": "Given N integers, print the second largest distinct integer. If fewer than 2 distinct integers exist, print NO.",
        "input_format": "Line 1: N. Line 2: N space-separated integers.",
        "output_format": "Print the second largest distinct integer, or NO.",
        "constraints": "1 <= N <= 10^5; -10^9 <= arr[i] <= 10^9",
        "sample_input": "5\n10 20 20 8 15",
        "sample_output": "15",
        "sample_explanation": "Distinct values sorted descending: 20, 15, 10, 8. Second largest is 15.",
        "hints": "Track `first` and `second` maximums in a single O(N) pass, skipping duplicates of `first`.",
        "starter_code": {
            "python": "import sys\n\ndata = sys.stdin.read().strip().split()\nif data:\n    n = int(data[0])\n    nums = list(map(int, data[1:1 + n]))\n    # TODO: print second largest distinct integer, or NO\n",
            "c": "#include <stdio.h>\n\nint main(void) {\n    int n;\n    if (scanf(\"%d\", &n) != 1) return 0;\n    // TODO: print second largest distinct integer, or NO\n    return 0;\n}\n",
            "java": "import java.util.*;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n        if (!sc.hasNextInt()) return;\n        int n = sc.nextInt();\n        // TODO: print second largest distinct integer, or NO\n    }\n}\n",
        },
        "test_cases": [
            {"input": "5\n10 20 20 8 15", "output": "15", "is_sample": True, "is_hidden": False},
            {"input": "3\n7 7 7", "output": "NO", "is_sample": False, "is_hidden": True},
            {"input": "4\n-1 -5 -2 -10", "output": "-2", "is_sample": False, "is_hidden": True},
        ],
    },
]

# Fix sample explanation for CareerPilot vowel question cleanly
CODING_SEED_BANK[3]["sample_input"] = "CareerPilot"
CODING_SEED_BANK[3]["sample_output"] = "5"
CODING_SEED_BANK[3]["sample_explanation"] = "Vowels in 'CareerPilot' are a, e, e, i, o (total 5)."

CODING_SEED_BANK.extend(EXPANDED_CODING_BANK)


def seed_coding_questions(db: Session) -> int:
    """Idempotently seed coding questions and public/hidden test cases."""
    existing_slugs = {row[0] for row in db.query(CodingQuestion.slug).all()}
    created = 0
    for item in CODING_SEED_BANK:
        if item["slug"] in existing_slugs:
            continue
        q = CodingQuestion(
            title=item["title"],
            slug=item["slug"],
            description=item["description"],
            input_format=item["input_format"],
            output_format=item["output_format"],
            constraints=item["constraints"],
            sample_input=item["sample_input"],
            sample_output=item["sample_output"],
            sample_explanation=item["sample_explanation"],
            difficulty=item["difficulty"],
            category=item["category"],
            marks=item["marks"],
            time_limit_seconds=item["time_limit_seconds"],
            memory_limit_mb=item.get("memory_limit_mb", 128),
            attempt_limit=None,
            starter_code_json=json.dumps(item["starter_code"]),
            hints=item.get("hints"),
            is_published=True,
        )
        db.add(q)
        db.flush()
        for idx, tc in enumerate(item["test_cases"], start=1):
            db.add(
                CodingTestCase(
                    question_id=q.id,
                    input_data=tc["input"],
                    expected_output=tc["output"],
                    is_sample=tc["is_sample"],
                    is_hidden=tc["is_hidden"],
                    marks_weight=1,
                    order_index=idx,
                )
            )
        created += 1
    if created:
        db.commit()
    return created
