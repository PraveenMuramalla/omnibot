import os
import re
from collections import defaultdict

def scan_and_remove_repeated_sections(directory_path):
    """
    Scans all Markdown files in a directory, identifies repeated sections across multiple files,
    and removes them. A section is defined as:
    - Content at the beginning of a file before any heading
    - A heading line (starting with "#") and all content until the next heading
    
    Args:
        directory_path: Path to the directory containing markdown files
    """
    # Find all markdown files in the directory (including subdirectories)
    md_files = []
    for root, _, files in os.walk(directory_path):
        for file in files:
            if file.endswith('.md'):
                md_files.append(os.path.join(root, file))
    
    print(f"Found {len(md_files)} Markdown files")
    
    # Extract content from all files
    file_contents = {}
    for file_path in md_files:
        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            file_contents[file_path] = f.read()
    
    # Find sections that might be repeated
    section_occurrences = defaultdict(list)
    
    for file_path, content in file_contents.items():
        # Split content into sections (a heading and everything until the next heading)
        # First, we'll find all heading positions
        heading_matches = list(re.finditer(r'^#+ .*$', content, re.MULTILINE))
        
        # Extract sections based on heading positions
        sections = []
        
        # Handle content before the first heading (if any)
        if not heading_matches or heading_matches[0].start() > 0:
            preamble_end = heading_matches[0].start() if heading_matches else len(content)
            preamble = content[0:preamble_end].strip()
            if preamble:  # Only add if there's actual content
                sections.append(preamble)
        
        # Process each heading and its content
        for i, match in enumerate(heading_matches):
            start_pos = match.start()
            # If this is the last heading, the section extends to the end of the file
            # Otherwise, it extends to the start of the next heading
            end_pos = len(content) if i + 1 >= len(heading_matches) else heading_matches[i + 1].start()
            section_content = content[start_pos:end_pos].strip()
            if section_content:  # Only add if there's actual content
                sections.append(section_content)
        
        # Record each section with its file
        for section in sections:
            section_occurrences[section].append(file_path)
    
    # Identify sections that appear in multiple files
    repeated_sections = {}
    for section, files in section_occurrences.items():
        if len(files) > 1:  # Section appears in multiple files
            repeated_sections[section] = files
    
    print(f"Found {len(repeated_sections)} repeated sections across multiple files")
    
    # Remove the repeated sections from the files
    for section, files in repeated_sections.items():
        # Get a preview of the section for logging (first line or first 50 chars)
        preview = section.split('\n')[0][:50] + ('...' if len(section) > 50 else '')
        print(f"Removing section starting with '{preview}' from {len(files)} files")
        
        for file_path in files:
            # Need to make sure we're removing complete sections, not partial matches
            original_content = file_contents[file_path]
            
            # Replace the section, being careful about newlines
            # This handles both the case where the section is at the beginning, middle, or end
            if original_content.startswith(section):
                # Section is at the beginning
                remaining = original_content[len(section):]
                file_contents[file_path] = remaining.lstrip('\n')
            elif original_content.endswith(section):
                # Section is at the end
                remaining = original_content[:-len(section)]
                file_contents[file_path] = remaining.rstrip('\n')
            else:
                # Section is in the middle
                # Use regex with re.escape to handle special characters in the section
                file_contents[file_path] = re.sub(
                    re.escape(section) + r'\n+', 
                    '', 
                    original_content
                )
    
    # Write the updated content back to the files
    for file_path, content in file_contents.items():
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    print("Completed removing repeated sections")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) != 2:
        print("Usage: python script.py <directory>")
        sys.exit(1)
    
    directory = sys.argv[1]
    scan_and_remove_repeated_sections(directory)

    