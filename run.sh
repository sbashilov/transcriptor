#!/usr/bin/env bash
# Load .env file if it exists
if [ -f .env ]; then
  set -a
  source .env
  set +a
fi

export FW_MODEL=${FW_MODEL:-small}
export FW_DEVICE=${FW_DEVICE:-cpu}
[ -n "$FW_COMPUTE" ] && export FW_COMPUTE
export RECORD_HOTKEY=${RECORD_HOTKEY:-cmd+shift}

echo "Python Voice Transcriber"
echo "========================"
echo "Model: $FW_MODEL"
echo "Device: $FW_DEVICE"
[ -n "$FW_COMPUTE" ] && echo "Compute type: $FW_COMPUTE"
echo "Press $RECORD_HOTKEY to record, release to stop."
echo ""

.venv/bin/python main.py
