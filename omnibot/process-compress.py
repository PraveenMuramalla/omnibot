import requests
import base64
import hashlib
import os
import json
import re
import openai

import util

def compress_string_llm(s):

    #print("Input:", s)

    SYSTEM_PROMPT = """The assistant is an AI-powered string compression engine that produces lossless LLM-interpreable compressed text from the user's input, according to the following instructions:

# URLs

All URLs must be preserved exactly with no compression.

# Word shortening

Aggressively use abbreviations, short-hand and misspelling to reduce the length of words, provided the result can be interpreted correctly by a LLM-based decompressor

# Content shortening

Aggressively use grammatical and sentence shorting to reduce the number of words, provided the result still conveys substantially the same meaning when interpreted by an LLM.

# Markdown formatting

All markdown formatting, such as for headings, bold, italics and tables, must be preserved exactly with no compression. Do not compress the titles or URLs in Markdown links.

# Response handling

Do not include any preamble or additional commentary in the response. Output the compressed text immediately and nothing else.

"""

    i = 0

    while i < 3:
        s_comp = util.ask(s, system=SYSTEM_PROMPT, model='google/gemini-flash').strip()
    
        if len(s_comp) > len(s):
            print("Error: Compressed string is longer than input.")
        i += 1

    if len(s_comp) > len(s):
        print("Warning - unable to compress, returning original string")
        return s

    #print("Output:", s_comp)

    return s_comp

def split_into_chunks(text, max_chunk_size=512):
    # If the entire text is smaller than max_chunk_size, return it as is
    if len(text) <= max_chunk_size:
        return [text]
    
    chunks = []
    current_chunk = ""
    
    for line in text.split('\n'):
        # Add newline character back (except for the first line in a chunk)
        line_to_add = line if not current_chunk else '\n' + line
        
        # Check if adding this line would exceed the max chunk size
        if len(current_chunk) + len(line_to_add) <= max_chunk_size:
            current_chunk += line_to_add
        else:
            # If the current chunk is not empty, add it to chunks
            if current_chunk:
                chunks.append(current_chunk)
            
            # Start a new chunk with the current line
            current_chunk = line
    
    # Add the last chunk if it's not empty
    if current_chunk:
        chunks.append(current_chunk)
    
    return chunks

import zstandard as zstd

import re

def compress_string_zstd(input_string):
    """Compress a string using zstd compression and output in b64"""
    # Convert string to bytes if it's not already
    if isinstance(input_string, str):
        input_bytes = input_string.encode('utf-8')
    else:
        input_bytes = input_string
    
    # Create a compressor object
    compressor = zstd.ZstdCompressor(level=19)
    
    # Compress the bytes
    compressed_bytes = compressor.compress(input_bytes)
    
    return base64.b64encode(compressed_bytes).decode('utf-8')

def decompress_string_zstd(compressed_string):
    """Decompress a zstd compressed b64 string back to a string."""
    # Create a decompressor object
    decompressor = zstd.ZstdDecompressor()
    
    # Decompress the bytes
    decompressed_bytes = decompressor.decompress(base64.b64decode(compressed_string.encode('utf-8')))
    
    # Convert bytes back to string
    return decompressed_bytes.decode('utf-8')

import smaz

def compress_string_smaz(input_string):
    """Compress a string using zstd compression and output in b64"""
   
    # Compress the bytes
    compressed_bytes = smaz.compress(input_string)
    
    return base64.b64encode(compressed_bytes).decode('utf-8')

def decompress_string_smaz(compressed_string):
    """Decompress a zstd compressed b64 string back to a string."""
    
    # Decompress the bytes
    decompressed_bytes = smaz.decompress(base64.b64decode(compressed_string.encode('utf-8')))
    
    # Convert bytes back to string
    return decompressed_bytes.decode('utf-8')

def compress_markdown_urls(markdown_text):
    """
    Find URLs in markdown links and images and apply the compress_string function to them.
    
    Args:
        markdown_text (str): The markdown text to process
        compress_string (callable): Function that takes a URL and returns a compressed version
        
    Returns:
        str: The processed markdown text with compressed URLs
    """
    # Regular expression to match markdown links and images
    # This pattern handles both [text](url) and ![alt](url)
    pattern = r'(!?\[.*?\]\()([^)]+)(\))'
    
    def replace_url(match):
        prefix = match.group(1)  # Everything before the URL (with opening parenthesis)
        url = match.group(2)     # The URL itself
        suffix = match.group(3)  # The closing parenthesis
        
        # Apply the compression function to the URL
        compressed_url = compress_string_smaz(url)
        
        return prefix + "z://" + compressed_url + suffix
    
    # Process all links and images
    result = re.sub(pattern, replace_url, markdown_text)
    
    return result

def compress_content(file):

    filename = os.path.basename(file)

    with open(file, 'r') as fp:
        content = fp.read()

    content_lines = content.split('\n\n')

    # filter out 'logo' blocks

    content_lines_filtered = []

    for line in content_lines:

        print("Input: ", line)

        if line.startswith('![_'):
            if 'berkeley lab' in line.lower() and 'logo' in line.lower():
                print("Skip Logo")
                continue
            else:
                # strip image reference
                match = re.match(r"!\[.*?]\(.*?\s\"(.*?)\"\)", line) # Non-greedy matching for robustness
                if match:
                    description = match.group(1)
                content_lines_filtered.append('**Img**: ' + compress_string_llm(description))
                print("Output:", content_lines_filtered[-1])
        elif line.startswith('[['):
            content_lines_filtered.append(line)
            print("Pass Thru", content_lines_filtered[-1])
        else:
            # remove multiple spaces            
            line = re.sub(r'\s+', ' ', line)

            # remove more than three --- consecutive
            line = re.sub(r'-{3,}', '-', line)

            # compress each line
            s_proc = []
            for s in split_into_chunks(line):
                #ss_proc = []
                #for ss in s.split('. '):
                #    ss_proc.append(compress_string(ss))
                s_proc.append(compress_string_llm(s))

            content_lines_filtered.append("\n".join(s_proc))
            print("Output:", content_lines_filtered[-1])

    compressed_content = "\n\n".join(content_lines_filtered)

    print(len(content), len(compressed_content), (1 - len(compressed_content) / len(content)))

    return compressed_content

md_files = []

# Walk through the directory
for root, dirs, files in os.walk("./data"):
    for file in files:
        if file.lower().endswith('.pdf.imgdes.final.md'):
            md_files.append(os.path.join(root, file))

# Iterate over each PDF file
i = 0

reprocess = False

for input_file in md_files:

    # Get the base file name
    base_name = os.path.splitext(input_file)[0]
    output_file = f"{base_name}.compressed-llm-flash.md"
    
    # Process if we're forcing reprocessing or if the output file doesn't exist yet
    if reprocess or not os.path.exists(output_file):
        content = compress_content(input_file)
        with open(output_file, 'w') as fp:
            fp.write(content)
