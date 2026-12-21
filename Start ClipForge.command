#!/bin/sh
set -eu
cd "$(dirname "$0")"
./clipforge start
open http://127.0.0.1:5175/
