#!/bin/bash
# Send one command to the driver: d.sh '{"p":0,"op":"shot","name":"menu"}'
curl -s -X POST "localhost:${PORT:-9333}" -d "$1"; echo
