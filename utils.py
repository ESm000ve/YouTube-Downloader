import os
import re

def sanitize_filename(name):
    """
    Sanitizes a string to be safe for use as a filename.
    """
    # Remove invalid characters
    s = re.sub(r'[\\/*?:"<>|]', "", name)
    # Replace spaces with underscores
    s = s.replace(" ", "_")
    return s

def create_directory(path):
    """
    Creates a directory if it doesn't exist.
    """
    if not os.path.exists(path):
        os.makedirs(path)

def parse_index_spec(spec: str) -> set[int]:
    """
    Parses strings like "1,3,5-7" into a set of indices.
    """
    indices = set()
    parts = spec.replace(" ", "").split(",")
    for part in parts:
        if "-" in part:
            try:
                start, end = map(int, part.split("-"))
                indices.update(range(start, end + 1))
            except ValueError:
                continue
        elif part.isdigit():
            indices.add(int(part))
    return indices

def indices_to_ranges(indices: list[int]) -> str:
    """
    Converts [1,2,3,5,6,9] -> "1-3,5-6,9".
    """
    if not indices:
        return ""
    
    indices = sorted(list(set(indices)))
    ranges = []
    if not indices:
        return ""
    
    start = indices[0]
    end = indices[0]
    
    for i in range(1, len(indices)):
        if indices[i] == end + 1:
            end = indices[i]
        else:
            if start == end:
                ranges.append(str(start))
            else:
                ranges.append(f"{start}-{end}")
            start = indices[i]
            end = indices[i]
            
    if start == end:
        ranges.append(str(start))
    else:
        ranges.append(f"{start}-{end}")
        
    return ",".join(ranges)

def filter_indices_by_keyword(entries, keyword) -> list[int]:
    """
    Returns indices (1-based) of entries matching the keyword in the title.
    """
    indices = []
    keyword = keyword.lower()
    for i, entry in enumerate(entries, 1):
        title = entry.get("title", "").lower()
        if keyword in title:
            indices.append(i)
    return indices
