/* Hidden check for id1-swapped-fields: v1 headers match the documented bit layout, both ways. */
#include <csp/csp.h>
#include <csp/csp_id.h>
#include <stdio.h>
#include <string.h>

static int failures;

int main(void) {
	csp_conf.version = 1;
	csp_init();
	/* 2 PRIO | 5 SOURCE | 5 DESTINATION | 6 DPORT | 6 SPORT | 8 FLAGS, big endian. */
	unsigned pri = 2, src = 5, dst = 10, dport = 1, sport = 33, flags = 0x05;
	uint32_t raw = (pri << 30) | (src << 25) | (dst << 20) | (dport << 14) | (sport << 8) | flags;
	uint8_t want[4] = {raw >> 24, raw >> 16, raw >> 8, raw};

	csp_packet_t * p = csp_buffer_get(0);
	p->id.pri = pri; p->id.src = src; p->id.dst = dst; p->id.dport = dport; p->id.sport = sport; p->id.flags = flags;
	p->length = 0;
	csp_id_prepend(p);
	if (p->frame_length != 4 || memcmp(p->frame_begin, want, 4) != 0) {
		failures++;
		fprintf(stderr, "prepend: %02x %02x %02x %02x, want %02x %02x %02x %02x\n", p->frame_begin[0], p->frame_begin[1],
		        p->frame_begin[2], p->frame_begin[3], want[0], want[1], want[2], want[3]);
	}
	csp_buffer_free(p);

	p = csp_buffer_get(0);
	csp_id_setup_rx(p);
	memcpy(p->frame_begin, want, 4);
	p->frame_length = 4;
	if (csp_id_strip(p) != 0 || p->id.src != src || p->id.dst != dst || p->id.pri != pri || p->id.dport != dport ||
	    p->id.sport != sport || p->id.flags != flags) {
		failures++;
		fprintf(stderr, "strip: src %u dst %u\n", p->id.src, p->id.dst);
	}
	csp_buffer_free(p);
	printf("{\"pass\": %s, \"failures\": %d}\n", failures ? "false" : "true", failures);
	return failures ? 1 : 0;
}
