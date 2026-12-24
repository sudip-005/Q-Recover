/* Probe a JPEG prefix without synthesizing an end marker at EOF.
 * Returns -1 for invalid input, 0 for suspended decoding or the exact
 * number of bytes consumed through the end marker. */
#include <stdio.h>
#include <setjmp.h>
#include <jpeglib.h>

struct errors {
    struct jpeg_error_mgr base;
    jmp_buf fail;
};

static void reject(j_common_ptr info) {
    longjmp(((struct errors *)info->err)->fail, 1);
}

static void message(j_common_ptr info, int level) {
    if (level < 0) reject(info);
}

static boolean suspend_input(j_decompress_ptr info) {
    (void)info;
    return FALSE;
}

/* jpeg_mem_src's skip callback assumes the default synthetic EOI. */
static void skip(j_decompress_ptr info, long count) {
    if (count <= 0) return;
    if ((size_t)count > info->src->bytes_in_buffer)
        longjmp(((struct errors *)info->err)->fail, 2);
    info->src->next_input_byte += count;
    info->src->bytes_in_buffer -= count;
}

/* Orthonormal inverse DCT basis, C(x,0) = 1/sqrt(8), otherwise
 * C(x,k) = cos(pi * (2*x+1) * k/16) / 2. */
static const double basis[8][8] = {
    {0.3535533906, 0.4903926402, 0.4619397663, 0.4157348062, 0.3535533906, 0.2777851165, 0.1913417162, 0.0975451610},
    {0.3535533906, 0.4157348062, 0.1913417162, -0.0975451610, -0.3535533906, -0.4903926402, -0.4619397663, -0.2777851165},
    {0.3535533906, 0.2777851165, -0.1913417162, -0.4903926402, -0.3535533906, 0.0975451610, 0.4619397663, 0.4157348062},
    {0.3535533906, 0.0975451610, -0.4619397663, -0.2777851165, 0.3535533906, 0.4157348062, -0.1913417162, -0.4903926402},
    {0.3535533906, -0.0975451610, -0.4619397663, 0.2777851165, 0.3535533906, -0.4157348062, -0.1913417162, 0.4903926402},
    {0.3535533906, -0.2777851165, -0.1913417162, 0.4903926402, -0.3535533906, -0.0975451610, 0.4619397663, -0.4157348062},
    {0.3535533906, -0.4157348062, 0.1913417162, 0.0975451610, -0.3535533906, 0.4903926402, -0.4619397663, 0.2777851165},
    {0.3535533906, -0.4903926402, 0.4619397663, -0.4157348062, 0.3535533906, -0.2777851165, 0.1913417162, -0.0975451610}
};

/* Estimate each sample before clipping to [0,255]. A splice can pass
 * the entropy decoder but yield extreme AC amplitudes. Use six times
 * the RMS quantization noise as a heuristic, allowing for DCT rounding.
 * Apply only to completed candidates to keep prefix search inexpensive. */
static int plausible_samples(j_decompress_ptr info, jvirt_barray_ptr *arrays) {
    for (int i = 0; i < info->num_components; ++i) {
        const jpeg_component_info *comp = &info->comp_info[i];
        const UINT16 *q = comp->quant_table->quantval;
        double energy = 0;
        for (int k = 0; k < 64; ++k) energy += (double)q[k] * q[k];
        /* Uniform rounding has variance q^2/12. Orthogonality preserves
         * total variance. Compare squared excursions to avoid a sqrt. */
        const double bound = 36 * energy / (64 * 12);
        for (JDIMENSION y = 0; y < comp->height_in_blocks; ++y) {
            JBLOCKROW row = (*info->mem->access_virt_barray)(
                (j_common_ptr)info, arrays[i], y, 1, FALSE)[0];
            for (JDIMENSION x = 0; x < comp->width_in_blocks; ++x) {
                double tmp[8][8] = {{0}};
                for (int k = 0; k < 64; ++k) {
                    if (!row[x][k]) continue;
                    double coeff = (double)row[x][k] * q[k];
                    for (int j = 0; j < 8; ++j)
                        tmp[k / 8][j] += coeff * basis[j][k % 8];
                }
                for (int r = 0; r < 8; ++r) {
                    for (int j = 0; j < 8; ++j) {
                        double sample = 128;
                        for (int k = 0; k < 8; ++k)
                            sample += basis[r][k] * tmp[k][j];
                        double excess = sample > 255 ? sample - 255 : -sample;
                        if (excess > 2 && (excess - 2) * (excess - 2) > bound)
                            return 0;
                    }
                }
            }
        }
    }
    return 1;
}

static long probe(struct jpeg_decompress_struct *info, struct errors *errors,
                  const unsigned char *data, unsigned long size, double *seam) {
    int code = setjmp(errors->fail);
    if (code) return code == 2 ? 0 : -1;
    jpeg_create_decompress(info);
    jpeg_mem_src(info, data, size);
    info->src->fill_input_buffer = suspend_input;
    info->src->skip_input_data = skip;
    if (jpeg_read_header(info, TRUE) == JPEG_SUSPENDED) return 0;
    if (info->progressive_mode || info->arith_code ||
        (double)info->image_width * info->image_height > 16000000)
        return -1;
    /* In buffered mode libjpeg exposes coefficient arrays before EOI.
     * Inspect only completed MCU rows. This also prunes invalid prefixes
     * before clipped RGB samples can hide a broken DC predictor. */
    if (info->data_precision != 8 || info->num_components > 4 ||
        info->comps_in_scan != info->num_components) return -1;
    info->buffered_image = TRUE;
    if (!jpeg_start_decompress(info)) return 0;
    jvirt_barray_ptr *arrays = jpeg_read_coefficients(info);
    if (!arrays) return -1;
    double previous[4] = {0};
    JDIMENSION next[4] = {0};
    for (;;) {
        int state = jpeg_consume_input(info);
        if (state == JPEG_SUSPENDED) return 0;
        if (state == JPEG_REACHED_SOS) return -1;
        if (state == JPEG_REACHED_EOI) break;
        if (state != JPEG_ROW_COMPLETED && state != JPEG_SCAN_COMPLETED) continue;
        for (int i = 0; i < info->num_components; ++i) {
            const jpeg_component_info *comp = &info->comp_info[i];
            if (!comp->quant_table || !comp->width_in_blocks) return -1;
            int step = comp->quant_table->quantval[0];
            int tolerance = step / 2 + 1;
            JDIMENSION stop = info->input_iMCU_row * comp->v_samp_factor;
            if (stop > comp->height_in_blocks) stop = comp->height_in_blocks;
            for (; next[i] < stop; ++next[i]) {
                JBLOCKROW row = (*info->mem->access_virt_barray)(
                    (j_common_ptr)info, arrays[i], next[i], 1, FALSE)[0];
                double mean = 0;
                for (JDIMENSION x = 0; x < comp->width_in_blocks; ++x) {
                    /* The unquantized DC is 8 times the level-shifted
                     * block mean. Allow half a step and DCT rounding. */
                    int dc = row[x][0] * step;
                    if (dc < -1024 - tolerance || dc > 1016 + tolerance) return -1;
                    mean += dc;
                }
                mean /= 8.0 * comp->width_in_blocks;
                double delta = mean - previous[i];
                if (delta < 0) delta = -delta;
                if (next[i] && delta > *seam) *seam = delta;
                previous[i] = mean;
            }
        }
    }
    for (int i = 0; i < info->num_components; ++i)
        if (next[i] != info->comp_info[i].height_in_blocks) return -1;
    if (!plausible_samples(info, arrays)) return -1;
    if (!jpeg_finish_decompress(info)) return 0;
    return (long)(size - info->src->bytes_in_buffer);
}

long inspect_prefix(const unsigned char *data, unsigned long size, double *seam) {
    struct jpeg_decompress_struct info = {0};
    struct errors errors;
    info.err = jpeg_std_error(&errors.base);
    errors.base.error_exit = reject;
    errors.base.emit_message = message;
    long result = probe(&info, &errors, data, size, seam);
    jpeg_destroy_decompress(&info);
    return result;
}

/* JPEG block boundaries are eight rows apart. A swap can leave the entropy
 * stream valid but introduce a horizontal break. Subtract the local texture
 * level, estimated from row pairs two pixels above and below the boundary. */
static double row_change(const unsigned char *row, size_t stride) {
    double total = 0;
    for (size_t x = 0; x < stride; ++x) {
        int change = (int)row[x] - row[stride + x];
        total += change < 0 ? -change : change;
    }
    return total / stride;
}

void block_edge_profile(const unsigned char *rgb, size_t width, size_t height,
                 double *edges) {
    const size_t stride = 3 * width;
    edges[0] = edges[1] = edges[2] = edges[3] = 0;
    /* Estimate texture from the 98th percentile of non-block edges.
     * A patterned image can have many large changes away from seams. */
    size_t bins[256] = {0}, count = 0;
    for (size_t y = 1; y < height; ++y) {
        if (y % 8 == 0) continue;
        ++bins[(unsigned)row_change(rgb + (y - 1) * stride, stride)];
        ++count;
    }
    size_t target = count / 50;
    int texture = 255;
    while (texture > 0 && bins[texture] <= target) {
        target -= bins[texture];
        --texture;
    }
    double scale = texture > 16 ? 16.0 / texture : 1.0;
    for (size_t y = 8; y + 2 < height; y += 8) {
        const unsigned char *row = rgb + (y - 1) * stride;
        double edge = row_change(row, stride)
            - (row_change(row - 2 * stride, stride)
               + row_change(row + 2 * stride, stride)) * 0.5;
        edge *= scale;
        /* Ignore outer borders for the single strong-edge test. */
        if (y >= 16 && y + 16 <= height && edge > edges[3]) edges[3] = edge;
        if (edge > edges[0]) {
            edges[2] = edges[1];
            edges[1] = edges[0];
            edges[0] = edge;
        } else if (edge > edges[1]) {
            edges[2] = edges[1];
            edges[1] = edge;
        } else if (edge > edges[2]) {
            edges[2] = edge;
        }
    }

}

/* Embedded previews are often edited and re-encoded. Check their stream
 * structure independently, without applying the join-ranking heuristics. */
static int read_preview(j_decompress_ptr info, struct errors *errors,
                        const unsigned char *data, unsigned long size) {
    if (setjmp(errors->fail)) return 0;
    jpeg_create_decompress(info);
    jpeg_mem_src(info, data, size);
    if (jpeg_read_header(info, TRUE) != JPEG_HEADER_OK ||
        (double)info->image_width * info->image_height > 16000000)
        return 0;
    if (!jpeg_read_coefficients(info) || info->src->bytes_in_buffer) return 0;
    return jpeg_finish_decompress(info);
}

int valid_preview(const unsigned char *data, unsigned long size) {
    struct jpeg_decompress_struct info = {0};
    struct errors errors;
    info.err = jpeg_std_error(&errors.base);
    errors.base.error_exit = reject;
    errors.base.emit_message = message;
    int result = read_preview(&info, &errors, data, size);
    jpeg_destroy_decompress(&info);
    return result;
}
