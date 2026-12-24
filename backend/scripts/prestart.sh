#! /usr/bin/env bash

set -e
set -x

# Create initial data in DB
python app/initial_data.py
