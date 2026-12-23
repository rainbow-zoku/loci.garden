#!/usr/bin/env bash
# ollama-setup.sh: retired.
#
# This script used to pull two Ollama models and print settings for
# ~/.loci/config.json. loci does not read those settings and runs no local
# model. This stub writes nothing and pulls nothing.
#
# Source: https://github.com/huximaxi/loci

cat <<'MSG'

loci: the Ollama setup is retired. Nothing was installed or changed.

loci does not run a model itself. It is plain text that any file-aware AI
can read, including one you run locally. To start:

  https://loci.garden/start.html

If an earlier run told you to add settings to ~/.loci/config.json, you can
delete them; loci does not read them. The models it pulled are still in
Ollama: "ollama list" shows them, and "ollama rm <name>" removes one.

MSG
exit 1
