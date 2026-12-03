# Footage

`stage_footage` with `FOOTAGE_PROVIDER=pexels`: one search per scene `search_query` (broadened to fewer words if
empty), best clip picked in one pass by orientation, duration ≥ scene length and resolution
(`footage/pexels.py::pick_clip`). Picks are sequential (cheap); downloads run with `DOWNLOAD_CONCURRENCY`.
`veo` generates clips instead (paid, untested).
