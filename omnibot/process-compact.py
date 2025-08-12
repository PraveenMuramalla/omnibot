import requests
import base64
import hashlib
import os
import sys
import json
import re
import openai

import util

def deduplicate_strings(strings):
    seen = {}
    result = []
    for s in strings:
        if s in seen:
            seen[s] += 1
            result.append(f"{s}_{seen[s]}")
        else:
            seen[s] = 1
            result.append(s)
    return result

def identify_chunks(content, max_length=8192*2):

    chunks_model = 'lbl/cborg-chat'

    content_lines = (content.replace("\r", "\n")).split("\n")

    chunks = []

    start = 0
    i = 0

    while start < len(content_lines):

        chunk = ''
        i = start

        # accumulate chunks until max size
        while i < len(content_lines):
            chunk += content_lines[i] + '\n'
            i += 1
            if i == len(content_lines) or (len(chunk) + len(content_lines[i]) >= max_length):
                break

        assert(chunk != '')

        #print("Analyzing Chunk:\n" + util.add_line_numbers(chunk))

        next_chunk = util.extract_json_from_string(
            util.ask(util.add_line_numbers(chunk), 
                    model=chunks_model, 
                    system="""You are an expert content chunking engine. The user prompt is an excerpt of a Markdown document extracted from a PDF, with line numbers added.
Read the document and identify the first and second logical chunks of a document, according to the following guidelines:

    - Each chunk should contain a logically grouped block of content, such as a paragraph, several sentences, a table, or similar content blocks, i.e., not merely a header, divider, or solitary sentence.
    - The chunks do not need to include the entire document - just the first two blocks identified as a logical coherent chunks.
    - Each entire chunk must be logical and coherent content.
    - The first chunk must start at line 1 and end at n
    - The second chunk must start at line n+1 and end at m
    - The first chunks should not end with a heading that could be logically associated with the second chunk.

    Output the following JSON data structure corresponding to the identified chunks.

        ```json
        [
            [1, n, "Concise title for chunk #1", "slug-for-chunk-1"],
            [n+1, m, "Concise title for chunk #2", "slug-for-chunk-2"]      
        ]
        ``` 
        
    Where, in the above example, lines 1 to n (inclusive) to the range of line numbers for the first identified chunk, and the concise title and slug are included as shown. 
    And, lines n+1 through m (inclusive) correspond to the second identified chunk.

    The slugs should be significantly more concise and short compared to the titles. Note that the first chunk must always start at line 1.

    First, explain your reasoning regarding the identification of the start and ending line numbers for the chunk. 
    Next, Confirm that your first chunk starts at line 1. Confirm that your first chunk includes the content of line n.
    Next, confirm that the first chunk does not end with a heading that might be logically associated with the start of the second chunk.
    Next, continue your reasoning process as long as necessary to confirm all rules have been satisfied.
    Next, output the JSON structure as demonstrated above - be sure to fence the JSON in backticks with the prefix 'json' as shown. Only output JSON once.
    After the JSON is output, do not provide any additional commentary.""", 
                    debug=True
            )
        )

        print("Found chunk", next_chunk[0])
        next_chunk = next_chunk[0]
        print("-----")
        print(util.add_line_numbers("\n".join(content_lines[next_chunk[0]+start-1:next_chunk[1]+start])))
        print("-----")

        #assert(next_chunk[0] == 1)

        chunks.append([next_chunk[0]+start, next_chunk[1]+start, next_chunk[2], next_chunk[3]])
        #print(json.dumps(chunks, indent=4))
        start += next_chunk[1]

    return chunks

def process_compact_content(file, model="lbl/cborg-chat"):

    filename = os.path.basename(file)

    with open(file, 'r') as fp:
        content = fp.read()

    content_lines = content.split('\n')

    # filter out 'logo' blocks and extra white space

    content_lines_filtered = []

    for line in content_lines:

        #print("Input: ", line)

        if line.startswith('![_'):
            if 'berkeley lab' in line.lower() and 'logo' in line.lower():
                print("Skip Berkeley Lab Logo")
                continue
            elif 'department of energy' in line.lower() and 'logo' in line.lower():
                print("Skip DOE Logo")
                continue
            else:
                # strip image reference
                match = re.match(r"!\[.*?]\(.*?\s\"([^\"]*)\"\)", line, re.DOTALL) # Non-greedy matching for robustness
                if match:
                    description = match.group(1)
                    print(description)
                else:
                    print(line)
                content_lines_filtered.append("<image-description>\n" + description + "\n</image-description>")
                #print("Output:", content_lines_filtered[-1])
        elif line.startswith('[['): # pass through these lines with no modification (links)
            content_lines_filtered.append(line)
        else:
            line = re.sub(r'\s+', ' ', line) # remove unnecessary extra whitespace
            content_lines_filtered.append(line)

    print(json.dumps(content_lines_filtered, indent=4))

    filtered_content = "\n".join(content_lines_filtered)

    total_lines = len(filtered_content.split("\n"))

    start = 1
    offset = 0
    all_chunks = []

    base_name = os.path.splitext(input_file)[0]
    chunks_file = f"{base_name}.chunks.json"

    if os.path.exists(chunks_file):
        with open(chunks_file, 'r') as fp:
            print("Loading chunk metadata...")
            all_chunks = json.load(fp)
    else: 
        all_chunks = identify_chunks(filtered_content)

    content_lines = filtered_content.split('\n')

    clean_chunks = []
    concise_chunks = [] # first level
    compact_chunks = [] # final level
    compress_chunks = [] # final with abbreviations

    # ensure slugs are unique
    all_chunks_transposed = list(zip(*all_chunks))
    all_chunks_transposed[3] = deduplicate_strings(all_chunks_transposed[3])
    all_chunks = [list(chunk) for chunk in zip(*all_chunks_transposed)]

    with open(chunks_file, 'w') as fp:
        print("Saving chunks metadata JSON")
        json.dump(all_chunks, fp, indent=4)

    print("Processing chunks", len(all_chunks))

    i = 0
    for c in all_chunks:
        chunk = '\n'.join(content_lines[c[0]-1:c[1]])

        print("Raw Input Chunk", c, len(chunk))
        print("------------------")
        print(chunk)
        print("------------------")

        assert(len(chunk) < 65535)

        # handle case of empty chunk
        if chunk.strip() == '':
            continue

        clean_chunk = util.ask(chunk, 
                               model=model, 
                               system="""You are an expert technical writer. The user input is an excerpt of Markdown extracted from a PDF document. It may contain OCR errors. Rewrite the input to as close as possible to an exact copy of the input but correcting any OCR errors. Use Markdown for formatting and LaTeX for mathematical equations. To avoid creating erroneous broken links, do not add output any Markdown links unless a specific href URL or fragment is found in the source document. Do not fence the markdown in ```markdown ... ```. Do not output any extraneous commentary - just perform the writing task.""", 
                               debug=True)
        print("------------------")

        print("Cleaned Chunk", len(clean_chunk), len(chunk))
        print("------------------")
        print(clean_chunk)
        print("------------------")

        compact_chunk = clean_chunk
        concise_chunk = None

        while True:

            print("Attempting to compact data...")
            print("------------------")
            try_compact_chunk = util.ask(compact_chunk, 
                                            model=model, 
                                            system="""You are an AI-powered technical writing compression engine that produces concise lossless text from the user's input, according to the following instructions:

# Content shortening

Rewrite content to be more concise, while maintaining clarity and conveying the same information. Do not omit items from any lists.

# Markdown and LaTeX formatting

To the extent possible, preserve and retain markdown formatting, such as for headings, bold, italics and tables.

# URLs

- All URLs in the source text must be preserved exactly with no compression.
- Do not under any circumstances create a URL link (or Markdown link) in the output, unless that exact URL was found in the user's input.

# Response handling

Do not include any preamble or additional commentary in the response. Output the compressed text immediately and nothing else. Do not fence the output in ```markdown ... ```.

""",
                                            debug=True)
            print("------------------")

            if concise_chunk is None:
                concise_chunk = try_compact_chunk

            if len(try_compact_chunk) < len(compact_chunk):
                print("Compacting:", len(try_compact_chunk), len(compact_chunk), len(clean_chunk), len(chunk))
                compact_chunk = try_compact_chunk
            else: # unable to compress any further
                print("Unable to further compress content - stopping")
                print("Final Copy:", len(compact_chunk), len(clean_chunk), len(chunk))
                print("------------------")
                print(compact_chunk)
                print("------------------")
                break

            # max compression ratio 90% or 100 characters
            if len(compact_chunk) < 50 or len(compact_chunk) < 0.2*len(chunk):
                print("Reached target compression ratio 80% / 50 characters - stopping")
                print("Final Copy:", len(compact_chunk), len(clean_chunk), len(chunk))
                print("------------------")
                print(compact_chunk)
                print("------------------")
                break

        ratio = 1.0
        clean_chunks.append(f'<chunk id="{c[3]}" compression="{ratio:.1f}">\n{clean_chunk}\n</chunk>')

        ratio = len(concise_chunk) / len(clean_chunk)
        print("Concise ratio", ratio)
        concise_chunks.append(f'<chunk id="{c[3]}" compression="{ratio:.1f}">\n{concise_chunk}\n</chunk>')

        ratio = len(compact_chunk) / len(clean_chunk)
        print("Compact ratio", ratio)
        compact_chunks.append(f'<chunk id="{c[3]}" compression="{ratio:.1f}">\n{compact_chunk}\n</chunk>')

        #compact_chunks.append(compact_chunk)
        #clean_chunks.append(clean_chunk)

        print("Attempting to compress final data...")
        print("------------------")
        try_compress_chunk = util.ask(compact_chunk, 
                                      model=model, 
                                      system="""You are an AI-powered string compression engine that produces lossless LLM-interpreable compressed text from the user's input, according to the following instructions:

# URLs

All URLs must be preserved exactly with no compression.

# Word shortening

Use abbreviations and short-hand to reduce the length of words, provided the result can be interpreted correctly by a LLM-based decompressor

# Content shortening

Use grammatical and sentence shorting to reduce the number of words, provided the result still conveys the same meaning when interpreted by an LLM.

# Markdown formatting

All markdown formatting, such as for headings, bold, italics and tables, must be preserved exactly with no compression. Do not compress the titles or URLs in Markdown links. To avoid creating erroneous broken links, do not add output any Markdown links unless a specific href URL or fragment is found in the source document. 

# Response handling

Do not include any preamble or additional commentary in the response. Output the compressed text immediately and nothing else. Do not fence the output in ```markdown ... ```.

""", 
                                      debug=True)
        print("------------------")
        print("Compressed chunk", len(try_compress_chunk), len(compact_chunk), len(clean_chunk), len(chunk))
        ratio = len(try_compress_chunk) / len(clean_chunk)
        compress_chunks.append(f'<chunk id="{c[3]}" compression="{ratio:.1f}">\n{try_compress_chunk}\n</chunk>')
        #compress_chunks.append(try_compress_chunk)

    print("Done.")

    model_safestr = model.replace('/', '_')

    base_name = os.path.splitext(input_file)[0]
    clean_file = f"{base_name}.clean.md"
    concise_file = f"{base_name}.concise.md"
    compact_file = f"{base_name}.compact.md"
    compress_file = f"{base_name}.compress.md"

    with open(clean_file, 'w') as fp:
        fp.write("\n".join(clean_chunks))

    with open(concise_file, 'w') as fp:
        fp.write("\n".join(concise_chunks))

    with open(compact_file, 'w') as fp:
        fp.write("\n".join(compact_chunks))

    with open(compress_file, 'w') as fp:
        fp.write("\n".join(compress_chunks))

data_dir = "./data"
if len(sys.argv) > 1:
    data_dir = os.path.join(data_dir, sys.argv[1])
md_files = []

# Walk through the directory
for root, dirs, files in os.walk(data_dir):
    for file in files:
        if file.lower().endswith('.imgdes.md'):
            md_files.append(os.path.join(root, file))

# Iterate over each md file
i = 0

reprocess = True
model = "lbl/cborg-chat"

if len(sys.argv) > 2:
    model = sys.argv[2]

for input_file in md_files:

    # Get the base file name
    base_name = os.path.splitext(input_file)[0]
    output_file = f"{base_name}.clean-{model}.md"

    # Process if we're forcing reprocessing or if the output file doesn't exist yet
    if reprocess or not os.path.exists(output_file):
        process_compact_content(input_file, model=model)
        #with open(f"{base_name}.clean.md", 'w') as fp:
        #    fp.write(clean_content)
        #with open(f"{base_name}.compact.md", 'w') as fp:
        #    fp.write(compact_content)
