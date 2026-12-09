# general
mkfile_path := $(abspath $(firstword $(MAKEFILE_LIST)))
current_dir := $(notdir $(patsubst %/,%,$(dir $(mkfile_path))))
current_abs_path := $(subst Makefile,,$(mkfile_path))

# pipeline constants
# PROJECT_NAME
project_name := "cell-tracking-clinic"
project_dir := "$(current_abs_path)"

# environment variables (optional: .env is not committed)
-include .env



open-ssh-login-node:
	code --remote ssh-remote+fe.ds ~/cell-tracking-clinic

.PHONY: segmentation-parameters
segmentation-parameters:
	python scripts/ultrack/run_segmentation_parameters.py $(ARGS)

# Docker (see README.md, "Docker"): tests, code checks and the CPU-only scripts
DOCKER_RUN := docker compose run --rm cell-tracking-clinic
# A Cell Tracking Challenge training dataset, downloaded into data/ctc/ (see README.md)
CTC_DATA := data/ctc/Fluo-N2DH-GOWT1
DEMO := output/docker-demo

.PHONY: docker-build docker-test docker-demo
docker-build:
	docker compose build

docker-test:
	$(DOCKER_RUN) pytest
	$(DOCKER_RUN) pre-commit run --all-files

# The CPU steps of the workflow on CTC sequence 01 (a few minutes):
# 1. how far cells move, from the reference tracking annotation;
# 2. the CTC silver-truth segmentation as a result without tracking (as for Cellpose alone);
# 3. its scores against the reference annotation.
docker-demo:
	$(DOCKER_RUN) python scripts/cls/cell_motion_stats.py $(CTC_DATA)/01_GT/TRA \
		--max_distance 15 --out_csv $(DEMO)/gt_motion.csv
	$(DOCKER_RUN) python scripts/cls/labels_to_ctc.py res $(CTC_DATA)/01_ST/SEG \
		$(DEMO)/silver_truth --single_frame
	$(DOCKER_RUN) ctc_evaluate --gt $(CTC_DATA)/01_GT --res $(DEMO)/silver_truth/01_RES \
		--seg --det