# Portable version of env_mac.sh (which is kept unchanged at the repository root because frozen hashes cover it).
# Source this from the repository root:   source env/mac.sh
# Assumes the three virtual environments and the openpi checkout live under $WRT_HOME (default ~/wrt); see docs/SETUP.md.
WRT_REPO=$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")/.." && pwd)
WRT_HOME=${WRT_HOME:-$HOME/wrt}
export MUJOCO_GL=${MUJOCO_GL:-cgl}
export PYOPENGL_PLATFORM=
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export LIBERO_CONFIG_PATH=$HOME/.libero
export PYTHONPATH=$WRT_REPO:$WRT_HOME/openpi/packages/openpi-client/src:$WRT_HOME/openpi/third_party/libero:${PYTHONPATH:-}
export WRT_FROZEN=$WRT_REPO/frozen_exp2.json WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip
source "$WRT_HOME/sim-venv/bin/activate"
# imageio-ffmpeg 0.5.1 ships no arm64 binary; borrow the one from the SmolVLA venv (only needed for writing videos)
FF=$(ls "$WRT_HOME"/lerobot-venv/lib/python3.10/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-* 2>/dev/null | head -1)
[ -n "$FF" ] && export IMAGEIO_FFMPEG_EXE=$FF
unset FF
