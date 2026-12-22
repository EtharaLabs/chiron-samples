# Shared by the code examples under docs/source/code_examples.
#
# Locate the Yosys build the examples run against: CMake puts it in a build
# directory beside the sources, while the CI build artifact is unpacked at the
# top of the tree.  Override YOSYS_BUILD_DIR or YOSYS to point elsewhere.

PROGRAM_PREFIX ?=

YOSYS_BUILD_DIR ?= ../../../../build
ifeq ($(wildcard $(YOSYS_BUILD_DIR)/$(PROGRAM_PREFIX)yosys),)
YOSYS_BUILD_DIR := ../../../..
endif

YOSYS ?= $(YOSYS_BUILD_DIR)/$(PROGRAM_PREFIX)yosys
