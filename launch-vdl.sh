#!/bin/bash

VDL_DIR="$HOME/VDL"

cd "$VDL_DIR" || exit 1

exec "$VDL_DIR/.venv/bin/python" -m vdl.main
