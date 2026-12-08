# macOS (Apple silicon) environment for warrant-rt; counterpart of the droplet's env.sh
export MUJOCO_GL=${MUJOCO_GL:-cgl}
export PYOPENGL_PLATFORM=
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export LIBERO_CONFIG_PATH=$HOME/.libero
export PYTHONPATH=/Users/user/Downloads/warrant/warrant-rt:$HOME/wrt/openpi/packages/openpi-client/src:$HOME/wrt/openpi/third_party/libero:${PYTHONPATH:-}
export WRT_FROZEN=/Users/user/Downloads/warrant/warrant-rt/frozen_exp2.json WRT_RESIZE=256 WRT_POLICY_ID=smolvla_libero@flip
source $HOME/wrt/sim-venv/bin/activate
export IMAGEIO_FFMPEG_EXE=/Users/user/wrt/lerobot-venv/lib/python3.10/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v9.0   # imageio-ffmpeg 0.5.1 ships no arm64 binary; video files only
