/* Hidden check for rtable-default-route: longest prefix wins, and the 0/0 default route matches the rest. */
#include <csp/csp.h>
#include <csp/csp_rtable.h>
#include <csp/csp_iflist.h>
#include <stdio.h>

static int failures;
static csp_iface_t a = {.name = "A"}, b = {.name = "B"}, c = {.name = "C"};

static void expect(uint16_t addr, csp_iface_t * want) {
	csp_route_t * r = csp_rtable_find_route(addr);
	csp_iface_t * got = r ? r->iface : NULL;
	if (got != want) {
		failures++;
		fprintf(stderr, "addr %u: got %s, want %s\n", addr, got ? got->name : "none", want ? want->name : "none");
	}
}

int main(void) {
	csp_conf.version = 2;
	csp_init();
	/* Default first, then more specific routes. */
	csp_rtable_set(0, 0, &b, CSP_NO_VIA_ADDRESS);
	csp_rtable_set(8, 12, &c, CSP_NO_VIA_ADDRESS);
	csp_rtable_set(10, 14, &a, CSP_NO_VIA_ADDRESS);
	expect(10, &a);
	expect(9, &c);
	expect(11, &c);
	expect(20, &b);
	expect(5000, &b);
	/* Default added last must not override a more specific route. */
	csp_rtable_clear();
	csp_rtable_set(10, 14, &a, CSP_NO_VIA_ADDRESS);
	csp_rtable_set(0, 0, &b, CSP_NO_VIA_ADDRESS);
	expect(10, &a);
	expect(30, &b);
	/* No default: unknown nodes have no route. */
	csp_rtable_clear();
	csp_rtable_set(10, 14, &a, CSP_NO_VIA_ADDRESS);
	expect(10, &a);
	expect(30, NULL);
	printf("{\"pass\": %s, \"failures\": %d}\n", failures ? "false" : "true", failures);
	return failures ? 1 : 0;
}
