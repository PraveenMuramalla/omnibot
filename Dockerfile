# ------------------------------------------------------------------------------
# Base image
# ------------------------------------------------------------------------------
FROM python:latest

# ------------------------------------------------------------------------------
# System-level requirements
# ------------------------------------------------------------------------------
#RUN apt-get update && \
#    apt-get install -y --no-install-recommends git && \
#    rm -rf /var/lib/apt/lists/* 

# ------------------------------------------------------------------------------
# Fetch the application source
# ------------------------------------------------------------------------------
RUN mkdir /opt/omnibot
RUN mkdir /opt/omnibot/context
COPY chat/*.py /opt/omnibot
COPY chat/requirements.txt /opt/omnibot
COPY context/*.md /opt/omnibot/context
WORKDIR /opt/omnibot

# ------------------------------------------------------------------------------
# Python dependencies (OK to “break system packages”)
# ------------------------------------------------------------------------------
#  1. Install everything in requirements.txt (if present)
#  2. Install the package itself (editable install not required in a container)
#
RUN if [ -f requirements.txt ]; then \
        pip install --no-cache-dir --break-system-packages -r requirements.txt ; \
    fi

# ------------------------------------------------------------------------------
# Runtime environment
# ------------------------------------------------------------------------------
# The Semantic Scholar API key must be supplied at run time, e.g.:
#   docker run -e CBORG_API_KEY=xxxxxxxx  ...
ENV CBORG_API_KEY=""
ENV CBORG_BASE_URL=""

# Expose the port used by the server; change if your server uses
# something other than 8000
EXPOSE 8000

# ------------------------------------------------------------------------------
# Launch the service
# ------------------------------------------------------------------------------
# uv run is used as requested:
CMD ["uvicorn", "omnibot:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "16"]
