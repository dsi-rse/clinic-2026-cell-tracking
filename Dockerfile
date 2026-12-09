# Docker image for the parts of the project that run on a CPU: the tests, the
# code checks (pre-commit), the CLS analysis scripts (for example
# scripts/cls/labels_to_ctc.py and cell_motion_stats.py) and CTC scoring
# (ctc_evaluate). Segmentation and tracking (Cellpose, Ultrack, EmbedTrack,
# KIT-GE) run on the DSI cluster with GPUs; see README.md.
FROM python:3.12-slim

# git is needed by pre-commit
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

# Let git work in the repository mounted from your computer (owned by another user)
RUN git config --system --add safe.directory /project

WORKDIR /project
COPY . /project

# The project package (src/cell_tracking), the development tools from
# pyproject.toml, and the CTC scoring tool (same version as
# environments/ctc-evaluation.yaml)
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir --group dev -e . py-ctcmetrics==1.3.3

CMD ["bash"]
