source env_mac.sh; unset WRT_CACHE; export WRT_REPLAN=50
python scripts/mac_f0_replay.py --ref ../ref/results/cache_smolvla_flip --out results/mac/f0
