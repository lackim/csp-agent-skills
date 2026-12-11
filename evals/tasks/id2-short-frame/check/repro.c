/* Hidden check for id2-short-frame: frames shorter than the header are rejected on v1 and v2. */
#include <csp/csp.h>
#include <csp/csp_id.h>
#include <stdio.h>
#include <string.h>

static int failures;

static void expect(int version, unsigned len) {
	unsigned header = version == 2 ? 6 : 4;
	csp_conf.version = version;
	csp_packet_t * p = csp_buffer_get(0);
	if (p == NULL) { failures++; return; }
	csp_id_setup_rx(p);
	memset(p->frame_begin, 0xA5, len);
	p->frame_length = len;
	int rc = csp_id_strip(p);
	int ok = len < header ? rc < 0 : (rc == 0 && p->length == len - header);
	if (!ok) {
		failures++;
		fprintf(stderr, "v%d len %u: rc %d length %u\n", version, len, rc, (unsigned)p->length);
	}
	csp_buffer_free(p);
}

int main(void) {
	csp_init();
	for (int v = 1; v <= 2; v++)
		for (unsigned len = 0; len <= 24; len++) expect(v, len);
	printf("{\"pass\": %s, \"failures\": %d}\n", failures ? "false" : "true", failures);
	return failures ? 1 : 0;
}
