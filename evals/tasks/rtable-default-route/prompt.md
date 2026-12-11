Since our ground station moved to this libcsp tree (2.1), nodes that are reachable only through the default route get no replies: connections to them time out. The default route is set with `csp_rtable_set(0, 0, kiss_iface, CSP_NO_VIA_ADDRESS)` and `csp_rtable_print()` shows it as `0/0 KISS`. Nodes that have their own route entry work. The route configuration is the same as before.

Find the cause and fix it in this repository.
