import os
import json
import re
import util


# @todo wrap each in web page URL

def import_content_website(root_path, exclude=None):

    results = []

    print("Importing:", root_path)

    # Walk through all subdirectories
    for dirpath, dirnames, filenames in os.walk(root_path):
        skip = False
        if exclude is not None:
            for x in exclude:
                if util.url_to_pathname(x.replace('/*', '').replace('*', '')) in dirpath:
                    print("Excluding:", dirpath)
                    skip = True
        if not skip:
            for filename in filenames:
                if filename.endswith(f'.compress.md'):
                    file_path = os.path.join(dirpath, filename)
                    print("Including:", file_path)
                    with open(file_path, 'r') as fp:
                        results.append(fp.read())
    
    # Join all results with separator
    final_content = "\n\n".join(results)

    print("Done.", len(final_content))
    
    return final_content

def import_content_file(path):

    filename = os.path.basename(path)

    with open('data/' + path + f'.imgdes.compress.md', 'r') as fp:
        content = fp.read()

    return (
        f'[[ * Start of Document Title="{filename}" * ]]\n' + 
        content + 
        '\n[[ * End of Document * ]]\n'
        )

def import_content_webpage(url):

    with open('./data/' + util.url_to_pathname(url) + f'page.pdf.imgdes.compress.md', 'r') as fp:
        content = fp.read()

    return (
        f'[[ * Start of Webpage URL="{url}" * ]]\n' + 
        content + 
        '\n[[ * End of Webpage * ]]\n'
        )

import sys

if __name__ == "__main__":

    # Check if the correct number of arguments are passed
    if len(sys.argv) != 2:
        print("Usage: python myscript.py ./bots/source-file.json")
        sys.exit(1)

    with open(sys.argv[1], 'r') as fp:
        sources = json.load(fp)['sources']

    context = []

    for k,v in sources.items():
        includes = []
        excludes = []
        type = None

        if 'type' in v:
            type = v['type']

        if isinstance(v, str):
            includes = [v]
            excludes = []

        if 'include' in v:
            if isinstance(v['include'], str):
                includes = [v['include']]
            else:
                includes = v['include']

        if 'exclude' in v:
            if isinstance(v['exclude'], str):
                excludes = v['exclude']
            else:
                excludes = v['exclude']

        if type == 'google_drive':
            print("Google Drive Link", v['id'])
            context.append(import_content_directory('./data/drive_google_com/' + v['id']))

        elif type == 'file':
            print("File", v['include'])
            filename = os.path.basename(v['include'])
            context.append(import_content_file(v['include']))

        else:
            # fetch for each item in includes
            for i in includes:

                filters = []

                if i.endswith("*"):
                    context.append(import_content_directory("./data/" + util.url_to_pathname(i[0:-1]), exclude=excludes))
                else:
                    context.append(import_content_webpage(i))

    # Split the original filename into directory and file extension parts
    directory, filename = os.path.split(sys.argv[1])
    name, ext = os.path.splitext(filename)

    # Construct the new filename with the desired extension
    context_file = os.path.join(f"context/{name}.context.compressed.md")

    with open(context_file, 'w') as fp:
        fp.write("\n\n".join(context))
    
    print("Done:", len("\n\n".join(context)))
