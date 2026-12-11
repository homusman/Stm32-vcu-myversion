# Firmware build identity

For every future firmware change in this repository, preserve automatic Git
revision prerelease identification in the displayed ZombieVerter version.
The version must identify the source revision used for the build; do not
hardcode a previous commit or hand-update the hash for each change.
Keep the dirty marker for uncommitted tracked changes, and verify incremental
builds refresh the identity after a new commit. Preserve numeric version 4 for
protocol compatibility. Include this convention when changing build paths.
