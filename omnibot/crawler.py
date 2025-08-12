import os
import sys
import json
import datetime
import asyncio
import re

from base64 import b64decode

from crawl4ai import RateLimiter
from crawl4ai import CrawlerMonitor, DisplayMode
from crawl4ai.async_dispatcher import MemoryAdaptiveDispatcher, SemaphoreDispatcher

from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode

from crawl4ai.deep_crawling.filters import FilterChain, URLPatternFilter, DomainFilter

from crawl4ai.deep_crawling import DFSDeepCrawlStrategy
from crawl4ai.content_scraping_strategy import LXMLWebScrapingStrategy

import util
import drive

browser_config = BrowserConfig(
    browser_type="chromium",
    headless=False,
    text_mode=False,
    verbose=True,
    user_data_dir="./browser-data",
    use_managed_browser=True,
    accept_downloads=False ,
    viewport_width=1280
)

dispatcher = MemoryAdaptiveDispatcher(
    memory_threshold_percent=50.0,  # Pause if memory exceeds this
    check_interval=1.0,             # How often to check memory
    max_session_permit=1,           # Maximum concurrent tasks
    rate_limiter=RateLimiter(       # Optional rate limiting
        base_delay=(2.0, 4.0),
        max_retries=10,              # Retry up to 5 times on rate-limiting errors
        rate_limit_codes=[429, 503]  # Handle these HTTP status code

    )
    #monitor=CrawlerMonitor(         # Optional monitoring
    #    max_visible_rows=15,
    #    display_mode=DisplayMode.DETAILED
    #),
)

dispatcher = SemaphoreDispatcher(
    max_session_permit=1,          # Maximum concurrent tasks
    rate_limiter=RateLimiter(      # Optional rate limiting
        base_delay=(0.5, 1.0),
        max_delay=60.0
    )
    #monitor=CrawlerMonitor(        # Optional monitoring
    #    max_visible_rows=15,
    #    display_mode=DisplayMode.DETAILED
    #)
)

domain_filter = DomainFilter(
    allowed_domains=[],
    blocked_domains=[]
)

url_filter = URLPatternFilter(patterns=[
    '^{url}(?!tag/|category/|author/|wp-login|wp-content)[^?]*$'
])

#url = "https://docs.google.com/document/d/1gCI7IVMxrED5_1TSGe1VaGyNdkuFsGnpB9Hhtv8v86Y/edit?usp=sharing"

# force url to have the same start domain, excluding 'tag' and 'category' trees
# and excluding query parameters

from crawl4ai import LLMConfig
from crawl4ai.content_filter_strategy import LLMContentFilter

llm_filter = LLMContentFilter(
    llm_config = LLMConfig(
        provider="openai/google/gemini-flash",
        api_token=os.environ.get('CBORG_API_KEY'),
        base_url='https://api.cborg.lbl.gov/v1'
    ), #or use environment variable
    instruction="""
    Focus on extracting the core educational content.
    Include:
    - Key concepts and explanations
    - Important code examples
    - Essential technical details
    - Main article content
    Exclude:
    - Navigation elements
    - Sidebars
    - Footer content
    - Snippets or previews from linked pages
    Format the output as clean markdown with proper code blocks and headers.
    """,
    #chunk_token_threshold=4096,  # Adjust based on your needs
    verbose=True
)

from crawl4ai.content_filter_strategy import PruningContentFilter

prune_filter = PruningContentFilter(
    threshold=0.5,
    threshold_type="dynamic",
    min_word_threshold=50
)

from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator

md_generator = DefaultMarkdownGenerator(
    content_filter=prune_filter,
    options={"ignore_links": False}
)

async def crawl_single(url):

    metadata = util.load_metadata(url)

    if metadata is not None:
        if 'date' in metadata['headers']:
            if util.days_ago(metadata['headers']['date']) < 7:
                print("Skipping already-fetched URL:", url)
                return

    crawler_config_simple = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        verbose=True,
        check_robots_txt=False, # Will respect robots.txt for each URL
        stream=False, # Enable streaming mode
        screenshot=True, 
        pdf=True,
        wait_for_images=True, 
        wait_until="networkidle",
        delay_before_return_html=15,
        remove_overlay_elements=True,
        magic=True,
        page_timeout=120000,  
        #adjust_viewport_to_content=True,
        scan_full_page=True,
        scroll_delay=1.0
    )

    async with AsyncWebCrawler(
        config=browser_config
        ) as crawler:
        # Minimal usage: The default dispatcher will be used
        result = await crawler.arun(
            url=url,
            config=crawler_config_simple
        )
        if result.success:
            # Process the result
            await process_result(result)
        else:
            print(f"Failed to crawl {result.url}: {result.error_message}")

async def crawl_recursive(url, filters):

    #incache_filter = util.InCacheFilter()
    #filters.append(incache_filter)
    
    crawler_config_recursive = CrawlerRunConfig(
        cache_mode=CacheMode.DISABLED,
        deep_crawl_strategy=DFSDeepCrawlStrategy(
            max_depth=4, 
            max_pages=10000,
            include_external=False, # only considers the top level domain, need filter to restrict subdomain also.
            filter_chain=FilterChain(filters)
        ),
        scraping_strategy=LXMLWebScrapingStrategy(),
        #markdown_generator=md_generator,
        verbose=True,
        check_robots_txt=False,  # Will respect robots.txt for each URL
        stream=True,  # Enable streaming mode
        screenshot=True, 
        pdf=True,
        wait_for_images=True, 
        delay_before_return_html=5,
        remove_overlay_elements=True,
        magic=True,
        wait_until="networkidle",
        page_timeout=120000,  
        adjust_viewport_to_content=False,
        scan_full_page=True,
        scroll_delay=1.0

        #page_timeout=30000,  
        #scan_full_page=True,
        #scroll_delay=0.2
    )

    async with AsyncWebCrawler(config=browser_config, dispatcher=dispatcher) as crawler:
        # Process results as they become available
        async for result in await crawler.arun(
            url,
            config=crawler_config_recursive
        ):
            if result.success:
                # Process each result immediately
                await process_result(result)
            else:
                print(f"Failed to crawl {result.url}: {result.error_message}")

def url_to_pathname(url):
    # Remove the protocol (http, https, ftp, etc.)
    pathname = re.sub(r'^\w+://', '', url)
    # Replace dots with underscores
    pathname = pathname.replace('.', '_')
    return pathname

async def process_result(result):

    #print(f"Successfully processed: {result.url}")
    #print(f"Title: {result.title[:50]}..." if result.title else "No title")
    #print(f"Content length: {len(result.content) if result.content else 0} bytes")

    #pdb.set_trace()

    path = "./data/" + url_to_pathname(result.url)
    os.makedirs(path, exist_ok=True)

    if result.success:
        
        if 'title' in result.metadata and result.metadata['title'].lower().count('page not found') > 0:
            print("Skipping Page Not Found Placeholder...")
            return

        # dump the screenshot, markdown, pdf, etc
        with open(path + '/' + 'page.html', 'w') as fp:
            fp.write(result.html)

        if result.pdf is not None:
            with open(path + '/' + 'page.pdf', 'wb') as fp:
                fp.write(result.pdf)

        if result.screenshot is not None:
            with open(path + '/' + 'screenshot.png', 'wb') as fp:
                fp.write(b64decode(result.screenshot))

        #print("Downloaded files", result.downloaded_files)

        with open(path + '/' + 'metadata.json', 'w') as fp:
            json.dump({
                'url': result.url,
                'date': str(datetime.date.today()),
                'metadata': result.metadata,
                'links': result.links,
                'media': result.media,
                'files': result.downloaded_files,
                'headers': result.response_headers
                }
                , fp)

    else:

        print('ERROR', result.error_message)

        # dump the screenshot, markdown, pdf, etc
        with open(path + '/' + 'error.txt', 'w') as fp:
            fp.write(result.error_message)

        with open(path + '/' + 'headers.json', 'w') as fp:
            json.dump(result.response_headers)


# crlaw4ai's URLPatternFilter is only used to include patterns
# this class flips it to exclude patterns
class ExcludeURLPatternFilter(URLPatternFilter):

    patterns = []

    def apply(self, url: str) -> bool:

        if super().apply(url):
            return False
        else:
            return True
        
from urllib.parse import urlparse

if __name__ == "__main__":

    # Check if the correct number of arguments are passed
    if len(sys.argv) != 2:
        print("Usage: python myscript.py ./bots/source-file.json")
        sys.exit(1)

    with open(sys.argv[1], 'r') as fp:
        sources = json.load(fp)['sources']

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
            drive.run_rclone_copyid(v['id'], title=k)
            continue

        if type == 'file':
            continue

        # fetch for each item in includes
        for i in includes:
            filters = []

            # setup the domain filter
            domain_filter = DomainFilter(
                allowed_domains = [urlparse(i).netloc],
                blocked_domains = []
            )
            filters.append(domain_filter)

            # custom excludes filter
            if len(excludes) > 0:
                excludes_filter = ExcludeURLPatternFilter(patterns=excludes)
                filters.append(excludes_filter)

            if i.endswith("*"):
                if type == 'wordpress':
                    # must start with base URL and exclude wordpress "junk"
                    # default wordpress junk-excluding filter
                    wordpress_filter = URLPatternFilter(patterns=[
                        f'^{i[0:-1]}(?!tag/|category/|author/|wp-login|wp-content|(.*@.*)|([^?]*[?].*)|([^#]*[#].*))*$'
                    ])
                    wordpress_filter = URLPatternFilter(patterns=[
                        f'^{i[0:-1]}(?!tag/|category/|author/|wp-login/|wp-content/|(.*@.*)|([^?]*[?].*)|([^#]*[#].*)).*$'
                    ])
                    filters.append(wordpress_filter)
                else:
                    # exclude email addresses and query strings
                    default_filter = URLPatternFilter(patterns=[
                        f'^{i[0:-1]}(?!(.*@.*)|([^?]*[?].*)).*$'
                    ])
                    filters.append(default_filter)

                print("Crawl recursive", i[0:-1], filters)
                asyncio.run(crawl_recursive(i[0:-1], filters))
            else:
                # fetch a single page
                print("Crawl single", i)
                asyncio.run(crawl_single(i))

    #base_url = sys.argv[1]

    #url = "https://" + domain + '/'

    #domain_filter = DomainFilter(
    #    allowed_domains=[],
    #    blocked_domains=[]
    #)

    #asyncio.run(crawl_recursive())

