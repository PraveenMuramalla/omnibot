"""
Usage: python omnibot/update.py botname
"""

import os
import sys
import json
import util
import time
import subprocess

if __name__ == "__main__":

    # Check if the correct number of arguments are passed
    if len(sys.argv) != 2:
        print("Usage: python myscript.py ./bots/source-file.json")
        sys.exit(1)

    # Check various paths to resolve the bot definition file
    botdef = None
    if os.path.exists(sys.argv[1]):
        botdef = sys.argv[1]
    elif os.path.exists('./bots' + sys.argv[1]):
        botdef = './bots/' + sys.argv[1]
    elif os.path.exists('./bots/' + sys.argv[1] + '.json'):
        botdef = './bots/' + sys.argv[1] + '.json'
    elif os.path.exists('../bots/' + sys.argv[1]):
        botdef = '../bots/' + sys.argv[1]
    elif os.path.exists('../bots/' + sys.argv[1] + '.json'):
        botdef = '../bots/' + sys.argv[1] + '.json'

    assert botdef is not None

    with open(botdef, 'r') as fp:
        sources = json.load(fp)['sources']

    # now we will check all the sources and see if they need to be updated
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

        # @todo add support for google folders
        # mapped to a local folder name

        if type == 'google_drive':
            print("Google Drive Link", v['id'])
            #context.append(import_content_directory('./data/drive_google_com/' + v['id']))

        elif type == 'file':

            print("File", v['include'])
            filename = os.path.basename(v['include'])
            if not os.path.exists('./data/' + v['include']):
                if v['source']:
                    print("File not found - attempting to load from source...")
                    
                    retries = 3
                    for attempt in range(retries):
                        try:
                            subprocess.run(
                                ['/usr/bin/curl', '-A', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
                                    '-o', f'./data/{v["include"]}', '--silent', '--fail', '--show-error', '--location', '--remote-header-name',
                                    '--remote-name-all', '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
                                    v['source']],
                                check=True)
                            if os.path.exists(f'./data/{v["include"]}'):
                                print("Download success.")
                                break
                        except subprocess.CalledProcessError as e:
                            print("Error", e)
                            pass
                        time.sleep(1)  # Wait before retrying
                    else:
                        raise Exception(f"Failed to download {v['source']} after {retries} attempts", result)

            #context.append(import_content_file(v['include']))

        else:
            # fetch for each item in includes
            for i in includes:

                filters = []

                # these are links to web pages - need to recrawl them

                #if i.endswith("*"):
                #    context.append(import_content("./data/" + util.url_to_pathname(i[0:-1]), exclude=excludes))
                #else:
                #    context.append(import_content("./data/" + util.url_to_pathname(i), exclude=excludes))


    # Split the original filename into directory and file extension parts
    directory, filename = os.path.split(sys.argv[1])
    name, ext = os.path.splitext(filename)

    # Construct the new filename with the desired extension
    #context_file = os.path.join(f"context/{name}.context.compressed.md")

    #with open(context_file, 'w') as fp:
    #    fp.write("\n\n".join(context))
    
    print("Sources updated.")
    
