#!/bin/bash
# Una vez por sesión: librerías y los modelos que controlan las voces.
set -euo pipefail
pip install -q --break-system-packages opencv-python-headless scipy soundfile sherpa-onnx pillow playwright 2>&1 | grep -i "error" || true
mkdir -p /tmp/oido && cd /tmp/oido; B=https://github.com/k2-fsa/sherpa-onnx/releases/download
[ -d sherpa-onnx-whisper-small ] || { curl -sfL --retry 3 -o w.tar.bz2 $B/asr-models/sherpa-onnx-whisper-small.tar.bz2; tar xjf w.tar.bz2; rm w.tar.bz2; }
[ -f hablante.onnx ] || curl -sfL --retry 3 -o hablante.onnx $B/speaker-recongition-models/3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx
echo listo
