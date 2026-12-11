/* Hidden check for sfp-oversize: a fragment larger than the announced total is rejected, without leaking. */
#include <csp/csp.h>
#include <csp/csp_sfp.h>
#include <endian.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int failures;

static csp_packet_t * fragment(uint32_t offset, uint32_t total, unsigned payload) {
	csp_packet_t * p = csp_buffer_get(0);
	for (unsigned i = 0; i < payload; i++) p->data[i] = (uint8_t)i;
	uint32_t hdr[2] = {htobe32(offset), htobe32(total)};
	memcpy(&p->data[payload], hdr, sizeof(hdr));
	p->length = payload + sizeof(hdr);
	p->id.flags = CSP_FFRAG;
	return p;
}

int main(void) {
	csp_conf.version = 2;
	csp_init();
	int before = csp_buffer_remaining();
	void * data;
	int size;

	/* A whole transfer in one fragment still works. */
	int rc = csp_sfp_recv_fp(NULL, &data, &size, 0, fragment(0, 20, 20));
	if (rc != CSP_ERR_NONE || size != 20 || data == NULL || ((uint8_t *)data)[19] != 19) {
		failures++;
		fprintf(stderr, "valid transfer: rc %d size %d\n", rc, size);
	}
	free(data);

	/* Fragments longer than the announced total are rejected. */
	unsigned cases[][2] = {{8, 40}, {1, 2}, {16, 17}};
	for (unsigned i = 0; i < 3; i++) {
		rc = csp_sfp_recv_fp(NULL, &data, &size, 0, fragment(0, cases[i][0], cases[i][1]));
		if (rc == CSP_ERR_NONE || data != NULL) {
			failures++;
			fprintf(stderr, "total %u payload %u: rc %d\n", cases[i][0], cases[i][1], rc);
		}
		free(data);
	}

	int after = csp_buffer_remaining();
	if (after != before) {
		failures++;
		fprintf(stderr, "buffers: %d before, %d after\n", before, after);
	}
	printf("{\"pass\": %s, \"failures\": %d, \"buffers_before\": %d, \"buffers_after\": %d}\n",
	       failures ? "false" : "true", failures, before, after);
	return failures ? 1 : 0;
}
