Our ground station runs this libcsp (2.1) with CSP v1 (`csp_conf.version = 1`) to talk to a satellite that runs libcsp 1.6. The satellite gets our packets but drops them: its log says they are addressed to another node. Two ground nodes that both run this tree talk to each other fine over v1. We do not use v2.

Find the cause and fix it in this repository.
