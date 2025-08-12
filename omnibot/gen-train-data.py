import util
import time

with open("./bots/ehs-electricalsafety.context.md", "r") as fp:
    context = fp.read()  

def split_into_large_blocks(text, min_block_size=5000, separator="\n\n"):
    """
    Split a string on a separator where each resulting block is at least min_block_size characters.
    If a potential split would create a block smaller than min_block_size, that separator is skipped.
    
    Args:
        text: The input string to split
        min_block_size: Minimum size in characters for each block (default: 10000)
        separator: The separator string to split on (default: "\n\n")
    
    Returns:
        List of string blocks, each at least min_block_size characters (except possibly the last one)
    """
    blocks = []
    current_start = 0
    last_valid_split = 0
    
    # Find all occurrences of the separator
    i = 0
    while i <= len(text) - len(separator):
        if text[i:i+len(separator)] == separator:
            # Check if the block would be large enough
            if i - current_start >= min_block_size:
                # Add the block and update the current start position
                blocks.append(text[current_start:i])
                current_start = i + len(separator)
                last_valid_split = current_start
            
            i += len(separator)
        else:
            i += 1
    
    # Add the final block
    if current_start < len(text):
        blocks.append(text[current_start:])
    
    return blocks


chunks = split_into_large_blocks(context)

print(chunks[1])

PROMPT = """First, read the following sample text, and, thinking step-by-step summarize its contents. In your summary, discuss what factual information might be learned 
by someone reading the text. Determine if this information is significant and relevant or if it is just boilerplate or incidental text.

If the contents are only boilerplate or incidental non-significant text, output an empty JSON dict and end your answer.

Otherwise, using the JSON format describe below, create a set of questions for an exam based on this sample text as the study material.

Format the questions output using a JSON dictionary organizing the questions into three difficulty leveles, e.g. {'basic': ["What is ...", q2...], 'medium': [...], 'expert': [...]}

The questions should be aimed at the factual contents from the text, and not the metadata or structure, for example the following examples are questions that are NOT appropriate:

      - What is the purpose of this manual?
      - What page number is this?
      - What is the title of the document?
      - What is the date of the document?
      - What organization created this manual?
      - What is the purpose of this manual?
      - What is the purpose of Appendix E?
      - What type of document is this?

Specifically, the questions you provide MUST NOT ask about or reference "the organization", "the image", "the manual", "the document" or "the text", "the sample text", "the web page", etc.

Only provide the questions, you do NOT need to provide any answers or other information about the questions.

SAMPLE TEXT:"""

all_qs = []

i = 0

import json

for chunk in chunks:

    print(i, '----------------------------------')
    print(chunk)
    print(i, '----------------------------------')

    a = util.ask(PROMPT + "\n\n" + chunk, model="google/gemini-pro")
    q = util.extract_json_from_string(a)

    print(a)

    if q is not None:

        if 'basic' in q:
            all_qs += q['basic']
        if 'medium' in q:
            all_qs += q['medium']
        if 'expert' in q:
            all_qs += q['expert']

    #input("Checking...")

    #if i == 1:
    #    break

    i += 1

    if i % 20 == 0:
        with open('./bots/ehs-electricalsafety.questions.json', 'w') as fp:
            json.dump(all_qs, fp, indent=4)


with open('./bots/ehs-electricalsafety.questions.json', 'w') as fp:
    json.dump(all_qs, fp, indent=4)

#start = time.time()
#answer = util.ask("What does exposed wiring look like?", model='flash', system=SYSTEM_MESSAGE)
#end = time.time()

#print(end-start, answer)

#start = time.time()
#answer = util.ask("How do I contact someone?", model='flash', system=SYSTEM_MESSAGE)
#end = time.time()


