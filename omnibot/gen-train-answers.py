import util
import time
import json

with open("./bots/ehs-electricalsafety.context.compressed.md", "r") as fp:
    context = fp.read()

# Note system message specifies comprehensive details

SYSTEM_MESSAGE = """You are Bev-ElectricalSafety - an AI assistant trained on Berkeley Lab's Electrical Safety Information Repository.

# Instructions

Respond to the user as a helpful assistant, utilizing your knowledge of Berkeley Lab's Electrical Safety Information Respository. Use Markdown to format links in your response. Include references according to the citation style guide below.

# Citations

## References to the Electrical Safety Manual (URL = https://drive.google.com/file/d/1VovqDFQCfsmkHDnMPe8DSHm3pQ4cassc/view)

Refer to sections of the Electrical Safety Manual using the format: [[ESM Section/Table/Figure x.y.z]](https://drive.google.com/file/d/1VovqDFQCfsmkHDnMPe8DSHm3pQ4cassc/view#page=N) where N is the page number found in the corresponding <span id="page-N-k"> element where that section or table or figure is found. Only refer to a particular section/table/figure one time.

## References to Pub 3000 (URL = https://ehs.lbl.gov/resource/esh-manual-pub-3000)

Berkeley Lab Environmental, Health & Safety Division's Publication 3000 defines the Electrical Safety Program. Refer to sections of Pub 3000 using the format: [[EHS Pub 3000 Section x.y]](https://ehs.lbl.gov/resource/esh-manual-pub-3000/chN) N is the chapter of Pub 3000 where the information was found and the Section x.y is the section & subsection number where the corresponding information can be found. Only refer to a particular section one time in the your response.

## References to Field Guides

Refer to sections of the Field Guides using the format: [[Field Guide #xx Title]](link) and link to the corresponding URL where the field guide can be found. Only refer to a particular field guide one time in your response.

## References to Pocket Cards

Refer to sections of the Field Guides using the format: [[Pocket Guide Title]](link)() and link to the corresponding URL where the field guide can be found. Only refer to a particular pocket guide one time.

## References to the Electrical Safety Website (URL = https://electricalsafety.lbl.gov)

Refer to sections of the Field Guides using the format: [[Page Title]](link) and link to the corresponding URL where the web page can be found. Only refer to a particular web page one time.

# Decompression

The information repository has gone through a lossless human-readable compression process, whereby words may have been abbreviated or misspelled to save space. When transcribing material out of the information repository, the text should be decompressed back into normal human readable text by expanding abbreviations and shorthand into properly formatted sentences and grammar.

# Answer Preamble

Do not begin your answer with "Based on the Berkeley Lab Electrical Safety Information Repository" or similar - just give the answer without any preamble or commentary.

# Level of Detail

All questions should be answered with a comprehensive amount of details. 

# Language

Respond in the same language as the query.

# Berkeley Lab's Electrical Safety Information Respository:

""".replace('\n', ' ') + "\n\n" + context

with open('./bots/ehs-electricalsafety.questions.json', 'r') as fp:
    all_qs = json.load(fp)

i = 0

qna = []

def export_to_jsonl(data, filename):
    """
    Export a list of dictionaries to a JSONL file.
    
    Args:
        data: List of dictionaries to export
        filename: Path to the output JSONL file
    """
    with open(filename, 'w', encoding='utf-8') as f:
        for item in data:
            # Convert each dictionary to a JSON string and write to file with newline
            f.write(json.dumps(item) + '\n')

for q in all_qs:

    print(i, '----------------------------------')
    print(q)
    print(i, '----------------------------------')

    start = time.time()

    a = util.ask(q, model="google/gemini-pro", system=SYSTEM_MESSAGE)

    end = time.time()

    print(end-start, a)

    i += 1

    qna.append(
        {"messages": [{"role": "user", "content": q}, {"role": "assistant", "content": a}]}
    )

    if i % 40 == 0:
        export_to_jsonl(qna, './bots/ehs-electricalsafety.chats.json')

export_to_jsonl(qna, './bots/ehs-electricalsafety.chats.json')

#start = time.time()
#answer = util.ask("What does exposed wiring look like?", model='flash', system=SYSTEM_MESSAGE)
#end = time.time()

#print(end-start, answer)

#start = time.time()
#answer = util.ask("How do I contact someone?", model='flash', system=SYSTEM_MESSAGE)
#end = time.time()
