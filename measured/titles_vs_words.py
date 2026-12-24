"""How often a name that is said in a video stands in its title or description.

    python measured/titles_vs_words.py measured/2026-12-24.csv
"""
import csv, sys
from collections import Counter

rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
where = Counter(row["name_is_in"] for row in rows)
print(f"{len({row['video'] for row in rows})} videos in which one of the names is said, {len(rows)} times a name in a video")
for place in ("title", "description only", "words only"):
    print(f"{place:17} {where[place]:4}  {where[place] / len(rows):.0%}")
print("\nname                      said in  in the title")
for name, said in Counter(row["name"] for row in rows).most_common():
    print(f"{name:25} {said:7}  {sum(row['name'] == name and row['name_is_in'] == 'title' for row in rows):7}")
