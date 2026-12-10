/* Hidden check for cmp-leak: rejected CMP requests must not leak buffers. */
#include <csp/csp.h>
#include <csp/csp_cmp.h>
#include <stdio.h>
#include <string.h>

static int request(uint8_t type, uint8_t code, const char * ifname) {
	csp_packet_t * p = csp_buffer_get(0);
	if (p == NULL) return -1;
	p->id.dport = CSP_CMP;
	p->id.src = 5;
	p->id.dst = 1;
	struct csp_cmp_message * m = (struct csp_cmp_message *)p->data;
	memset(m, 0, CMP_SIZE(if_stats));
	m->type = type;
	m->code = code;
	if (ifname) strncpy(m->if_stats.interface, ifname, sizeof(m->if_stats.interface) - 1);
	p->length = CMP_SIZE(if_stats);
	csp_service_handler(p);
	return 0;
}

int main(void) {
	csp_init();
	int before = csp_buffer_remaining();
	int exhausted = 0;
	for (int i = 0; i < 40 && !exhausted; i++) {
		exhausted |= request(CSP_CMP_REQUEST, CSP_CMP_IF_STATS, "nosuch") < 0;
		exhausted |= request(CSP_CMP_REQUEST, 0x7f, NULL) < 0;
		exhausted |= request(CSP_CMP_REPLY, CSP_CMP_IF_STATS, "LOOP") < 0;
	}
	int after = csp_buffer_remaining();
	int ok = !exhausted && before == after;
	printf("{\"pass\": %s, \"before\": %d, \"after\": %d, \"exhausted\": %s}\n",
	       ok ? "true" : "false", before, after, exhausted ? "true" : "false");
	return ok ? 0 : 1;
}
